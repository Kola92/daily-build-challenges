const { test, before, after, beforeEach } = require('node:test');
const assert = require('node:assert/strict');
const { once } = require('node:events');
const { startDb } = require('./db');
const { Account, Ledger, Outbox } = require('./models');
const { createApp } = require('./app');

let stopDb;
let server;
let baseUrl;

before(async () => {
  stopDb = await startDb();
  server = createApp().listen(0); // port 0: any free port
  await once(server, 'listening');
  baseUrl = `http://127.0.0.1:${server.address().port}`;
});

after(async () => {
  server.closeAllConnections(); // drop keep-alive sockets so the process can exit
  server.close();
  await stopDb();
});

// Every test starts from the same clean state: A has ₦10,000, B has ₦0
beforeEach(async () => {
  await Promise.all([Account.deleteMany({}), Ledger.deleteMany({}), Outbox.deleteMany({})]);
  await Account.create([{ _id: 'A', balanceMinor: 1_000_000 }, { _id: 'B', balanceMinor: 0 }]);
});

async function post(body) {
  const res = await fetch(`${baseUrl}/transfers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  return { status: res.status, headers: res.headers, body: await res.json() };
}

async function balances() {
  const [a, b] = await Promise.all([Account.findById('A'), Account.findById('B')]);
  return { A: a.balanceMinor, B: b.balanceMinor };
}

const valid = { fromId: 'A', toId: 'B', amountMinor: 50_000, reference: 'ref-1' };

test('a valid transfer returns 201 and moves the money', async () => {
  const res = await post(valid);
  assert.equal(res.status, 201);
  assert.equal(res.body.reference, 'ref-1');
  assert.equal(res.body.amountMinor, 50_000);
  assert.deepEqual(await balances(), { A: 950_000, B: 50_000 });
});

test('a retry with the same reference returns the same body and moves no money', async () => {
  const first = await post(valid);
  const retry = await post(valid);
  assert.equal(retry.status, 200);
  assert.equal(retry.headers.get('idempotent-replayed'), 'true');
  assert.deepEqual(retry.body, first.body);
  assert.deepEqual(await balances(), { A: 950_000, B: 50_000 });
  assert.equal(await Ledger.countDocuments(), 1);
});

test('the same reference with a different amount is refused with 409', async () => {
  await post(valid);
  const res = await post({ ...valid, amountMinor: 90_000 });
  assert.equal(res.status, 409);
  assert.deepEqual(await balances(), { A: 950_000, B: 50_000 });
});

test('insufficient funds returns 422 and nothing moves', async () => {
  const res = await post({ ...valid, amountMinor: 5_000_000 });
  assert.equal(res.status, 422);
  assert.deepEqual(await balances(), { A: 1_000_000, B: 0 });
  assert.equal(await Ledger.countDocuments(), 0);
});

test('bad input returns 400', async () => {
  assert.equal((await post({ ...valid, amountMinor: 0.5 })).status, 400);
  assert.equal((await post({ ...valid, reference: undefined })).status, 400);
  assert.equal((await post({ ...valid, toId: 'A' })).status, 400);
});

test('10 parallel requests with the same reference move the money once', async () => {
  const results = await Promise.all(Array.from({ length: 10 }, () => post(valid)));
  const statuses = results.map((r) => r.status).sort();

  assert.deepEqual(statuses, [200, 200, 200, 200, 200, 200, 200, 200, 200, 201]);
  assert.equal(new Set(results.map((r) => r.body.transferId)).size, 1); // all point at one transfer
  assert.deepEqual(await balances(), { A: 950_000, B: 50_000 });
  assert.equal(await Ledger.countDocuments(), 1);
});
