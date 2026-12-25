'use strict';
// The HTTP behaviour, with a fake cursor so it runs in a second, no Mongo needed.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const { Readable } = require('node:stream');
const { makeApp } = require('../app');

const ROWS = 20000;
function* docs() {
  for (let i = 0; i < ROWS; i += 1) {
    yield { postedAt: new Date(Date.UTC(2025, 0, 1) + i * 60000), narration: i % 7 ? 'POS' : 'A, B', amountMinor: (i % 101) - 50 };
  }
}
const TOTAL = [...docs()].reduce((s, d) => s + d.amountMinor, 0);

let lastCursor;
const app = makeApp({
  openCursor: () => (lastCursor = Readable.from(docs())),
  summary: async () => ({ count: ROWS, sum: String(TOTAL) }),
  loadAll: async () => [...docs()],
});
let server;
let base;
before(async () => {
  server = app.listen(0);
  await new Promise((ok) => server.once('listening', ok));
  base = `http://127.0.0.1:${server.address().port}/accounts/ACC-0001`;
});
after(() => server.close());

// GET a URL and collect the body. Resolves with { body, error } even if the socket dies.
function get(url) {
  return new Promise((resolve) => {
    let body = '';
    http.get(url, (res) => {
      res.setEncoding('utf8');
      res.on('data', (c) => { body += c; });
      res.on('end', () => resolve({ body, error: null }));
      res.on('error', (error) => resolve({ body, error }));
    }).on('error', (error) => resolve({ body, error }));
  });
}

test('full download: every row plus header and trailer, totals match', async () => {
  const { body, error } = await get(`${base}/statement.csv`);
  assert.equal(error, null);
  const lines = body.trimEnd().split('\n');
  assert.equal(lines.length, ROWS + 2);
  assert.equal(lines.at(-1), `#TRAILER,${ROWS},${TOTAL}`);
});

test('client hangs up: the cursor is closed within 1 second', async () => {
  await new Promise((resolve) => {
    const req = http.get(`${base}/statement.csv`, (res) => {
      res.once('data', () => {
        const t0 = Date.now();
        lastCursor.once('close', () => {
          assert.ok(Date.now() - t0 < 1000);
          resolve();
        });
        req.destroy();   // the customer closes the tab
      });
    });
    req.on('error', () => {});
  });
});

test('failAt: the connection is killed and there is no trailer', async () => {
  const { body, error } = await get(`${base}/statement.csv?failAt=10000`);
  assert.ok(error, 'expected the socket to be cut');
  assert.ok(!body.includes('#TRAILER'));
});

test('naive and streaming give the same file, byte for byte', async () => {
  const [a, b] = await Promise.all([get(`${base}/statement.csv`), get(`${base}/statement-naive.csv`)]);
  assert.equal(a.body, b.body);
});
