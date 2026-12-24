// The drop's acceptance criteria as a node:test suite. Run with: npm test
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const { startDb } = require('../db');
const { Account, Ledger } = require('../models');
const { createApp } = require('../app');

let stopDb;
let server;
let base;
let crashNext = false;

before(async () => {
  stopDb = await startDb();
  const app = createApp({
    afterClaim: async () => {
      if (crashNext) {
        crashNext = false;
        throw new Error('simulated crash after claim');
      }
    },
  });
  server = await new Promise((resolve) => {
    const s = app.listen(0, '127.0.0.1', () => resolve(s));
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

// Each test uses its own accounts, so the tests never affect each other
async function seed(prefix, fromBalance) {
  const from = `${prefix}-from`;
  const to = `${prefix}-to`;
  await Account.create([{ _id: from, balanceMinor: fromBalance }, { _id: to, balanceMinor: 0 }]);
  return { from, to };
}

test('10 parallel requests with the same key and body debit exactly once', async () => {
  const { from, to } = await seed('parallel', 100000);
  const key = crypto.randomUUID();
  const body = { fromId: from, toId: to, amountMinor: 25000 };

  const responses = await Promise.all(Array.from({ length: 10 }, () => post(key, body)));

  const fresh = responses.filter((r) => r.status === 201 && !r.replayed);
  const others = responses.filter((r) => !(r.status === 201 && !r.replayed));
  assert.equal(fresh.length, 1, 'exactly one request did the work');
  for (const r of others) {
    assert.ok((r.status === 201 && r.replayed) || r.status === 409, `unexpected ${r.status}`);
  }
  assert.equal(await Ledger.countDocuments({ fromId: from }), 1);
  assert.equal(await balance(from), 75000);
  assert.equal(await balance(to), 25000);
});

test('same key with a different amount gives 422 and moves no more money', async () => {
  const { from, to } = await seed('reuse', 100000);
  const key = crypto.randomUUID();

  assert.equal((await post(key, { fromId: from, toId: to, amountMinor: 50000 })).status, 201);
  const changed = await post(key, { fromId: from, toId: to, amountMinor: 40000 });

  assert.equal(changed.status, 422);
  assert.equal(await balance(from), 50000);
  assert.equal(await Ledger.countDocuments({ fromId: from }), 1);
});

test('requests that fail validation leave balances unchanged', async () => {
  const { from, to } = await seed('invalid', 100000);
  const badBodies = [
    { fromId: from, toId: to, amountMinor: -5 },
    { fromId: from, toId: to, amountMinor: 10.5 },
    { fromId: from, toId: to, amountMinor: '5000' },
    { fromId: from, toId: from, amountMinor: 5000 },
    { fromId: from, amountMinor: 5000 },
  ];

  for (const body of badBodies) {
    const res = await post(crypto.randomUUID(), body);
    assert.equal(res.status, 400, JSON.stringify(body));
  }
  assert.equal(await balance(from), 100000);
  assert.equal(await balance(to), 0);
  assert.equal(await Ledger.countDocuments({ fromId: from }), 0);
});

test('a crash right after the claim does not lock the key forever', async () => {
  const { from, to } = await seed('crash', 100000);
  const key = crypto.randomUUID();
  const body = { fromId: from, toId: to, amountMinor: 1000 };

  crashNext = true;
  assert.equal((await post(key, body)).status, 500);
  assert.equal(await balance(from), 100000, 'the crash moved no money');

  const retry = await post(key, body);
  assert.equal(retry.status, 201);
  assert.equal(retry.replayed, false);
  assert.equal(await balance(from), 99000);
  assert.equal(await Ledger.countDocuments({ fromId: from }), 1);
});

test('10 parallel transfers with different keys can never overdraw the account', async () => {
  const { from, to } = await seed('drain', 100000);
  const body = { fromId: from, toId: to, amountMinor: 30000 };

  const responses = await Promise.all(Array.from({ length: 10 }, () => post(crypto.randomUUID(), body)));

  const ok = responses.filter((r) => r.status === 201).length;
  const refused = responses.filter((r) => r.status === 422).length;
  assert.equal(ok, 3, 'only 3 x 30000 fit in 100000');
  assert.equal(refused, 7);
  assert.equal(await balance(from), 10000);
  assert.equal(await balance(to), 90000);
});
