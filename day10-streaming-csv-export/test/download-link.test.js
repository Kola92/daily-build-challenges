'use strict';
// The browser flow over HTTP: authenticated POST for a link, then a plain GET with it.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const { Readable } = require('node:stream');
const { makeApp } = require('../app');
const { makeTokens } = require('../tokens');

function* docs() {
  for (let i = 0; i < 100; i += 1) yield { postedAt: new Date(Date.UTC(2025, 0, 1, 0, i)), narration: 'POS', amountMinor: i };
}
const app = makeApp({
  openCursor: () => Readable.from(docs()),
  summary: async () => ({}),
  tokens: makeTokens({ secret: 'test-secret' }),
  apiKeys: { 'demo-kola': 'ACC-0001' },
});
let server;
let base;
before(async () => {
  server = app.listen(0);
  await new Promise((ok) => server.once('listening', ok));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => server.close());

const askForLink = (key, account = 'ACC-0001') =>
  fetch(`${base}/accounts/${account}/statement-tokens`, { method: 'POST', headers: key ? { Authorization: `Bearer ${key}` } : {} });

test('no bearer key: no link', async () => {
  assert.equal((await askForLink()).status, 401);
});

test("a key can't get a link for someone else's account", async () => {
  assert.equal((await askForLink('demo-kola', 'ACC-0002')).status, 401);
});

test('the link downloads once, then is refused', async () => {
  const { url, expiresInSeconds } = await (await askForLink('demo-kola')).json();
  assert.equal(expiresInSeconds, 60);
  const first = await fetch(base + url);
  assert.equal(first.status, 200);
  assert.match(await first.text(), /#TRAILER,100,4950\n$/);
  const second = await fetch(base + url);
  assert.equal(second.status, 401);
  assert.equal(await second.text(), 'download link already used');
});

test('without a token the export is refused', async () => {
  const res = await fetch(`${base}/accounts/ACC-0001/statement.csv`);
  assert.equal(res.status, 401);
});
