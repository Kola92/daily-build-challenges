# Day 10: Streaming a big CSV export with backpressure

`GET /accounts/:id/statement.csv` streams 500,000 transactions from MongoDB to the customer without loading them into memory. Express, Mongoose, `stream.pipeline`, and mongodb-memory-server for a local database.

## How it works

- A Mongoose cursor reads 1,000 documents at a time (`.lean().cursor({ batchSize: 1000 })`).
- An object-mode Transform (`csv.js`) turns each document into one CSV line.
- `pipeline(cursor, toCsv(), res)` obeys backpressure: when the socket is full, it stops reading the cursor, so no new batch is fetched from Mongo. If the customer hangs up, it closes the cursor.
- The last line is `#TRAILER,<rows>,<sum>`. A file without it is incomplete.
- After the first byte, a 500 is impossible, so a failure halfway kills the connection (`res.destroy`). It never calls `res.end()`, which would make a short file look complete.

## CSV safety

- Fields with a comma, quote or newline are quoted, and quotes inside are doubled.
- Narrations starting with `=`, `+`, `-`, `@`, tab or carriage return get a leading `'`, so Excel shows them as text instead of running them (CSV injection).
- Amounts are whole kobo, checked to be safe integers. The total is a BigInt.

## Files

| File | What it does |
|------|--------------|
| `csv.js` | Escaping, formula guard, the Transform and its trailer |
| `app.js` | The routes: streaming export, naive export (for comparison), summary, download links |
| `db.js` | In-memory MongoDB, the model, a fixed-seed generator, the cursor |
| `tokens.js` | 60-second, single-use, HMAC-signed download links |
| `memory.js` | Logs RSS every second while a download runs |
| `server.js` | Seeds 500,000 rows and serves everything, plus `public/index.html` |
| `test/` | 21 node:test tests (CSV, HTTP behaviour with a fake cursor, download links) |

## Run it

```bash
npm install
npm test
node server.js
```

Then open http://localhost:3000 and press **Download statement**. Or with curl:

```bash
URL=$(curl -s -X POST -H 'Authorization: Bearer demo-kola' localhost:3000/accounts/ACC-0001/statement-tokens | sed -E 's/.*"url":"([^"]+)".*/\1/')
curl -s --limit-rate 200k -o out.csv "localhost:3000$URL"
tail -1 out.csv
```

## Results on my laptop (Windows, Node 20, 500,000 rows, about 27 MB)

| Run | Peak memory over start |
|-----|------------------------|
| Streaming, client at 200 KB/s | +46.8 MB |
| Streaming, client at 1 MB/s | +116.7 MB (garbage waiting for the collector, not queued data) |
| `cursor.on('data')` + `res.write()`, ignoring backpressure, 1 MB/s | +155.7 MB |
| Naive: `find().lean()`, then one big string, 1 MB/s | +380.4 MB (557.6 MB in total) |

- Streaming and naive produce byte-for-byte identical files.
- Streaming memory doesn't grow with the size of the statement. Naive memory grows with every row.
- Customer hangs up: `cursor closed` logged 5 ms later.
- `?failAt=250000`: curl exits 18 (partial file), and there's no trailer.
- `.pipe()` with `res.end()` on error: curl exits 0 with half a file, and the cursor is never closed.

## Stretch: browser downloads without buffering

`HttpClient.get(url, { responseType: 'blob' })` holds the whole file in the tab before your code sees a byte. A plain navigation streams to disk instead, but it can't send an `Authorization` header. So:

1. An authenticated `POST /accounts/:id/statement-tokens` returns a link with a token: 60 seconds, single use, HMAC-signed, tied to the account.
2. The page sets `window.location.href` to that link, and the browser downloads it to disk.

In Angular the same thing is a few lines:

```ts
@Injectable({ providedIn: 'root' })
export class StatementDownloadService {
  private http = inject(HttpClient);

  async download(accountId: string) {
    // the auth interceptor adds the Bearer token to this call
    const { url } = await firstValueFrom(
      this.http.post<{ url: string }>(`/accounts/${accountId}/statement-tokens`, {}));
    window.location.href = url; // streams to disk; no blob in memory
  }
}
```

Used tokens are remembered in memory, which only works with one server. With several, keep them in Redis with a 60-second expiry.

## Still to watch in production

- `compression()` and nginx `proxy_buffering` can undo streaming. Test with a slow curl.
- MongoDB closes idle cursors after about 10 minutes, so a very slow client can get `CursorNotFound` partway.
