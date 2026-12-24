// The drop's real scenario, end to end: the server does the transfer, but the response
// never reaches the phone. The Vue composable retries against the real Express + MongoDB app.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import { reactive } from 'vue';
import db from '../db.js';
import models from '../models.js';
import appModule from '../app.js';
import { useIdempotentSubmit } from '../client/useIdempotentSubmit.mjs';

const { Account, Ledger } = models;
let stopDb;
let server;
let base;

before(async () => {
  stopDb = await db.startDb();
  server = await new Promise((resolve) => {
    const s = appModule.createApp().listen(0, '127.0.0.1', () => resolve(s));
  });
  base = `http://127.0.0.1:${server.address().port}`;
});

after(async () => {
  server.closeAllConnections();
  await new Promise((resolve) => server.close(resolve));
  await stopDb();
});

// Sends the transfer. The first time, the server does the work but we throw away its answer,
// exactly like a phone whose connection drops just before the response arrives.
function flakyNetwork(body) {
  let dropNext = true;
  return async (key) => {
    const res = await fetch(`${base}/transfers`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify(body),
    });
    if (dropNext) {
      dropNext = false;
      await res.arrayBuffer();
      throw new TypeError('network timeout');
    }
    return res;
  };
}

async function balance(id) {
  return (await Account.findById(id).lean()).balanceMinor;
}

test('response lost on the way back: the retry gets a replay and money moves once', async () => {
  await Account.create([{ _id: 'lost-from', balanceMinor: 100000 }, { _id: 'lost-to', balanceMinor: 0 }]);
  const form = reactive({ fromId: 'lost-from', toId: 'lost-to', amountMinor: 25000 });
  const { submit } = useIdempotentSubmit(flakyNetwork(form), { input: form, sleep: async () => {} });

  const res = await submit();

  assert.equal(res.status, 201);
  assert.equal(res.headers.get('idempotent-replayed'), 'true', 'the retry was answered from the saved response');
  assert.equal(await balance('lost-from'), 75000, 'debited once, not twice');
  assert.equal(await Ledger.countDocuments({ fromId: 'lost-from' }), 1);
});

test('the WRONG way, for comparison: a new key on every attempt debits twice', async () => {
  await Account.create([{ _id: 'naive-from', balanceMinor: 100000 }, { _id: 'naive-to', balanceMinor: 0 }]);
  const send = flakyNetwork({ fromId: 'naive-from', toId: 'naive-to', amountMinor: 25000 });

  // What crypto.randomUUID() inside the click handler does: a fresh key per attempt
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      await send(crypto.randomUUID());
      break;
    } catch {
      // timed out, so the user taps Pay again
    }
  }

  assert.equal(await balance('naive-from'), 50000, 'the customer paid twice');
  assert.equal(await Ledger.countDocuments({ fromId: 'naive-from' }), 2);
});
