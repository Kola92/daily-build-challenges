const { test, before, after, beforeEach } = require('node:test');
const assert = require('node:assert/strict');
const { setTimeout: sleep } = require('node:timers/promises');
const { startDb } = require('./db');
const { Account, Ledger, Outbox } = require('./models');
const { transfer } = require('./transfer');

// Which worker to test: the real one by default, or another file via OUTBOX_IMPL
const { drainOutbox } = require(process.env.OUTBOX_IMPL || './outbox');

let stopDb;

before(async () => {
  stopDb = await startDb();
});

after(async () => {
  await stopDb();
});

beforeEach(async () => {
  await Promise.all([Account.deleteMany({}), Ledger.deleteMany({}), Outbox.deleteMany({})]);
  await Account.create([{ _id: 'A', balanceMinor: 1_000_000 }, { _id: 'B', balanceMinor: 0 }]);
});

const move = (reference, options) =>
  transfer({ fromId: 'A', toId: 'B', amountMinor: 50_000, reference }, options);

test('a transfer writes exactly one pending SMS', async () => {
  await move('r1');
  const rows = await Outbox.find().lean();
  assert.equal(rows.length, 1);
  assert.equal(rows[0].reference, 'r1');
  assert.equal(rows[0].status, 'pending');
  assert.match(rows[0].payload.text, /₦500\.00/);
});

test('a crash after the debit leaves no SMS behind', async () => {
  await assert.rejects(move('r2', { failAfterDebit: true }));
  assert.equal(await Outbox.countDocuments(), 0);
});

test('50 racing transfers: the callback reruns, but each success gets one SMS', async (t) => {
  let attempts = 0;
  const results = await Promise.allSettled(
    Array.from({ length: 50 }, (_, i) => move(`race-${i}`, { onAttempt: () => { attempts += 1; } })),
  );
  const succeeded = results.filter((r) => r.status === 'fulfilled').length;

  const sent = [];
  await drainOutbox(async (payload, reference) => { sent.push(reference); });

  t.diagnostic(`callback ran ${attempts} times for 50 transfers; an SMS sent from inside it would have gone out ${attempts} times`);
  assert.equal(succeeded, 20);
  assert.ok(attempts >= 50);
  assert.equal(sent.length, 20);
  assert.equal(new Set(sent).size, 20);
});

test('two workers at once still send each SMS once', async () => {
  for (let i = 0; i < 20; i += 1) await move(`w-${i}`);

  const sent = [];
  const slowSend = async (payload, reference) => {
    await sleep(5); // a real SMS call takes time, which is when workers overlap
    sent.push(reference);
  };
  await Promise.all([drainOutbox(slowSend), drainOutbox(slowSend)]);

  assert.equal(sent.length, 20);
  assert.equal(new Set(sent).size, 20);
  assert.equal(await Outbox.countDocuments({ status: 'sent' }), 20);
});

test('a failed send is retried on the next run, then sent once', async () => {
  await move('r-fail');

  await drainOutbox(async () => { throw new Error('SMS gateway down'); });
  let row = await Outbox.findOne({ reference: 'r-fail' }).lean();
  assert.equal(row.status, 'pending');
  assert.equal(row.attempts, 1);

  const sent = [];
  await drainOutbox(async (payload, reference) => { sent.push(reference); });
  row = await Outbox.findOne({ reference: 'r-fail' }).lean();
  assert.deepEqual(sent, ['r-fail']);
  assert.equal(row.status, 'sent');
  assert.equal(row.attempts, 2);
});
