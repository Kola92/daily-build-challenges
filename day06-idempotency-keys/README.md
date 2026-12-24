# Day 06: idempotency keys for payment POSTs

One tap must never turn into two debits, even when the network times out and the app retries. Express + MongoDB on the server, a Vue 3 composable on the client.

## How it works

- **Client:** `useIdempotentSubmit` makes one `Idempotency-Key` per transfer the user meant. It reuses the key on every retry (network error or 409, waiting 300, 600 then 1200 ms) and makes a new one only after a success or a form change.
- **Claim:** one atomic insert on a unique index `{ scope, key }`, scoped to the sending account. No `findOne` first.
- **Replay rules:** same body and completed gives the saved status and body with `Idempotent-Replayed: true`. Still in progress gives 409. A different body gives 422. The body fingerprint is SHA-256 of canonical JSON (sorted keys).
- **One transaction:** debit (`$gte` in the filter), credit, ledger row, and "key COMPLETED + saved response" commit together.
- **Crashes:** a thrown error frees the key. A process that dies outright leaves a 30 s lease (`lockedUntil`), after which a retry takes the key over atomically. A `lockToken` (fencing token) changes on every takeover and is checked before any money moves, so a slow worker that lost the key can't move money or free it.
- **Safety net:** a unique ledger index `{ fromId, idempotencyKey }`.

## Results

- `npm test`: 19 tests pass. `check1.js` 7/7, `check2.js` 16/16.
- Without the unique index: 10 parallel claims all won, leaving 10 records.
- Without freeing the key after a crash: every retry got 409 until the key expired.
- Without the fingerprint check: a request for 40000 kobo got the 50000 kobo transfer's 201 replayed.
- Without the lease condition: 10 takeovers won instead of 1.
- New key per attempt in the client: a lost response debited the customer twice.
- Found along the way: the token was first checked only at the end of the transaction, so a stale worker got as far as the ledger write before the unique index stopped it. The check now runs first.

## Run it

    npm install
    npm test
