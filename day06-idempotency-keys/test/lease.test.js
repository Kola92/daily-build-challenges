// Stretch goal: a lease, so a worker that dies mid-request can't lock a key forever.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const { startDb } = require('../db');
const { Account, Ledger, Idempotency } = require('../models');
const { createApp, runTransfer } = require('../app');
const { requestHash, takeOver, claimKey } = require('../idempotency');

let stopDb;
let server;
let base;

before(async () => {
  stopDb = await startDb();
  server = await new Promise((resolve) => {
    const s = createApp().listen(0, '127.0.0.1', () => resolve(s));
  });
  base = `http://127.0.0.1:${server.address().port}`;
});

after(async () => {
  server.closeAllConnections();
  await new Promise((resolve) => server.close(resolve));
  await stopDb();
});

async function post(key, body) {
  const res = await fetch(`${base}/transfers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
    body: JSON.stringify(body),
  });
  return { status: res.status, replayed: res.headers.get('idempotent-replayed') === 'true', body: await res.json() };
}

async function balance(id) {
  return (await Account.findById(id).lean()).balanceMinor;
}

async function seed(prefix) {
  const from = `${prefix}-from`;
  const to = `${prefix}-to`;
  await Account.create([{ _id: from, balanceMinor: 100000 }, { _id: to, balanceMinor: 0 }]);
  return { from, to };
}

// A record left behind by a worker that died. secondsLeft < 0 means the lease has run out.
async function deadWorkerRecord(scope, key, body, secondsLeft) {
  return Idempotency.create({
    scope, key, requestHash: requestHash(body), status: 'IN_PROGRESS',
    lockToken: 'dead-worker', lockedUntil: new Date(Date.now() + secondsLeft * 1000),
  });
}

test('a key whose lease ran out is taken over and the transfer goes through', async () => {
  const { from, to } = await seed('expired');
  const key = crypto.randomUUID();
  const body = { fromId: from, toId: to, amountMinor: 1000 };
  await deadWorkerRecord(from, key, body, -5);

  const res = await post(key, body);

  assert.equal(res.status, 201);
  assert.equal(res.replayed, false);
  assert.equal(await balance(from), 99000);
  assert.equal((await Idempotency.findOne({ scope: from, key }).lean()).status, 'COMPLETED');
});

test('a key whose lease is still running gives 409', async () => {
  const { from, to } = await seed('live');
  const key = crypto.randomUUID();
  const body = { fromId: from, toId: to, amountMinor: 1000 };
  await deadWorkerRecord(from, key, body, 30);

  assert.equal((await post(key, body)).status, 409);
  assert.equal(await balance(from), 100000);
});

test('10 takeovers racing on the same expired record: exactly one wins', async () => {
  const { from, to } = await seed('race');
  const key = crypto.randomUUID();
  const stale = await deadWorkerRecord(from, key, { fromId: from, toId: to, amountMinor: 1000 }, -5);

  // All 10 start from the same old snapshot, like 10 retries that read it at the same moment
  const results = await Promise.all(Array.from({ length: 10 }, () => takeOver(stale.toObject())));

  const winners = results.filter(Boolean);
  assert.equal(winners.length, 1, `${winners.length} takeovers won`);
  assert.notEqual(winners[0].lockToken, 'dead-worker');
});

test('a slow worker that lost its key can neither finish nor free it', async () => {
  const { from, to } = await seed('fence');
  const key = crypto.randomUUID();
  const transfer = { fromId: from, toId: to, amountMinor: 1000 };
  const hash = requestHash(transfer);

  // Worker 1 claims the key, then stalls until its lease runs out
  const slow = await claimKey({ scope: from, key, hash });
  await Idempotency.updateOne({ _id: slow.record._id }, { $set: { lockedUntil: new Date(Date.now() - 1000) } });

  // Worker 2 retries, takes the key over and finishes the transfer
  const fast = await claimKey({ scope: from, key, hash });
  assert.equal(fast.takenOver, true);
  assert.equal((await runTransfer(fast.record, transfer, key)).code, 201);

  // Worker 1 wakes up: its old lockToken no longer matches, so its whole transaction rolls back
  await assert.rejects(runTransfer(slow.record, transfer, key), /lost the idempotency key/);
  const freed = await Idempotency.deleteOne({ _id: slow.record._id, status: 'IN_PROGRESS', lockToken: slow.record.lockToken });
  assert.equal(freed.deletedCount, 0, 'the slow worker could not free the key');

  assert.equal(await balance(from), 99000, 'debited exactly once');
  assert.equal(await Ledger.countDocuments({ fromId: from }), 1);
});
