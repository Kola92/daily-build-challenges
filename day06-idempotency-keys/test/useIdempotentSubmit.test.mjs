// The Vue composable on its own: no browser, no database. Vue's reactivity runs fine in Node.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { reactive } from 'vue';
import { useIdempotentSubmit } from '../client/useIdempotentSubmit.mjs';

const ok = { ok: true, status: 201 };
const noSleep = async () => {};

// A fake server call that answers from a script and records every key it was sent
function scripted(...answers) {
  const keys = [];
  const fn = async (key) => {
    keys.push(key);
    const next = answers.length > 1 ? answers.shift() : answers[0];
    if (next instanceof Error) throw next;
    return next;
  };
  return { fn, keys };
}

test('network errors are retried with the SAME key', async () => {
  const { fn, keys } = scripted(new TypeError('timeout'), new TypeError('timeout'), ok);
  const { submit } = useIdempotentSubmit(fn, { sleep: noSleep });

  const res = await submit();

  assert.equal(res.status, 201);
  assert.equal(keys.length, 3);
  assert.equal(new Set(keys).size, 1, 'all 3 attempts sent one key');
});

test('409 (still in progress) is retried with the same key', async () => {
  const { fn, keys } = scripted({ ok: false, status: 409 }, ok);
  const { submit } = useIdempotentSubmit(fn, { sleep: noSleep });

  assert.equal((await submit()).status, 201);
  assert.equal(new Set(keys).size, 1);
});

test('after a success, the next transfer gets a new key', async () => {
  const { fn, keys } = scripted(ok);
  const { submit } = useIdempotentSubmit(fn, { sleep: noSleep });

  await submit();
  await submit();

  assert.notEqual(keys[0], keys[1]);
});

test('after giving up, the next tap REUSES the key', async () => {
  const { fn, keys } = scripted(new TypeError('offline'));
  const { submit } = useIdempotentSubmit(fn, { sleep: noSleep });

  assert.equal(await submit(), null);
  assert.equal(keys.length, 4, '1 try + 3 retries');
  await submit();
  assert.equal(new Set(keys).size, 1, 'the user tapping Pay again must not make a new transfer');
});

test('changing the form makes a new key', async () => {
  const form = reactive({ toId: 'B', amountMinor: 50000 });
  const { fn, keys } = scripted(new TypeError('offline'));
  const { submit } = useIdempotentSubmit(fn, { input: form, retries: 0, sleep: noSleep });

  await submit();
  form.amountMinor = 40000;
  await submit();

  assert.notEqual(keys[0], keys[1]);
});

test('a final error like 422 is not retried', async () => {
  const { fn, keys } = scripted({ ok: false, status: 422 });
  const { submit } = useIdempotentSubmit(fn, { sleep: noSleep });

  assert.equal((await submit()).status, 422);
  assert.equal(keys.length, 1);
});

test('a double tap while sending makes only one request', async () => {
  const { fn, keys } = scripted(ok);
  const { submit } = useIdempotentSubmit(fn, { sleep: noSleep });

  const [a, b] = await Promise.all([submit(), submit()]);

  assert.equal(keys.length, 1);
  assert.equal(a, b);
});

test('retries back off: 300 ms, then 600 ms, then 1200 ms', async () => {
  const delays = [];
  const { fn } = scripted(new TypeError('offline'));
  const { submit } = useIdempotentSubmit(fn, { sleep: async (ms) => { delays.push(ms); } });

  await submit();

  assert.deepEqual(delays, [300, 600, 1200]);
});
