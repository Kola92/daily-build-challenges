// Step 2 check: POST /transfers follows every replay rule from the drop.
const crypto = require('node:crypto');
const { startDb } = require('./db');
const { Account, Ledger, Idempotency } = require('./models');
const { createApp } = require('./app');
const { requestHash } = require('./idempotency');

const results = [];
function check(label, ok, detail = '') {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${label}${detail ? `  (${detail})` : ''}`);
}

async function balances() {
  const rows = await Account.find().sort({ _id: 1 }).lean();
  return Object.fromEntries(rows.map((a) => [a._id, a.balanceMinor]));
}
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

(async () => {
  const stopDb = await startDb();
  let crashNext = false;
  const app = createApp({
    afterClaim: async () => {
      if (crashNext) {
        crashNext = false;
        throw new Error('simulated crash after claim');
      }
    },
  });
  const server = await new Promise((resolve) => {
    const s = app.listen(0, '127.0.0.1', () => resolve(s));
  });
  const base = `http://127.0.0.1:${server.address().port}`;

  async function post(key, body) {
    const headers = { 'Content-Type': 'application/json' };
    if (key) headers['Idempotency-Key'] = key;
    const res = await fetch(`${base}/transfers`, { method: 'POST', headers, body: JSON.stringify(body) });
    return { status: res.status, replayed: res.headers.get('idempotent-replayed') === 'true', body: await res.json() };
  }

  try {
    await Account.create([
      { _id: 'A', balanceMinor: 100000 },
      { _id: 'B', balanceMinor: 0 },
      { _id: 'C', balanceMinor: 5000 },
    ]);
    const pay = { fromId: 'A', toId: 'B', amountMinor: 50000 };

    // Bad requests are refused before anything happens
    check('no Idempotency-Key header gives 400', (await post(null, pay)).status === 400);
    check('a key that is not a UUID gives 400', (await post('abc123', pay)).status === 400);
    const before = await balances();
    const bad = await post(crypto.randomUUID(), { fromId: 'A', toId: 'B', amountMinor: -5 });
    check('a negative amount gives 400', bad.status === 400);
    check('balances unchanged after a failed validation', same(await balances(), before));

    // First request does the work, repeats get the first answer back
    const K1 = crypto.randomUUID();
    const first = await post(K1, pay);
    check('first request moves the money (201)', first.status === 201 && same(await balances(), { A: 50000, B: 50000, C: 5000 }));
    const again = await post(K1, pay);
    check('same key + same body replays the first answer',
      again.status === 201 && again.replayed && same(again.body, first.body));
    check('the replay moved no money and wrote no new ledger row',
      same(await balances(), { A: 50000, B: 50000, C: 5000 }) && (await Ledger.countDocuments()) === 1);
    const reordered = await post(K1, { amountMinor: 50000, toId: 'B', fromId: 'A' });
    check('same body in a different key order still replays', reordered.status === 201 && reordered.replayed);

    // Same key, different request
    const changed = await post(K1, { ...pay, amountMinor: 40000 });
    check('same key with a different amount gives 422', changed.status === 422, changed.body.error);
    const otherAccount = await post(K1, { fromId: 'C', toId: 'B', amountMinor: 5000 });
    check('same key from another account is a new transfer',
      otherAccount.status === 201 && !otherAccount.replayed && same(await balances(), { A: 50000, B: 55000, C: 0 }));

    // A deterministic failure is saved and replayed too
    const K2 = crypto.randomUUID();
    const broke = await post(K2, { fromId: 'A', toId: 'B', amountMinor: 999999 });
    const brokeAgain = await post(K2, { fromId: 'A', toId: 'B', amountMinor: 999999 });
    check('insufficient funds gives 422 and the retry replays it',
      broke.status === 422 && brokeAgain.status === 422 && brokeAgain.replayed, broke.body.error);

    // Another request is still working on this key
    const K3 = crypto.randomUUID();
    const busy = { fromId: 'A', toId: 'B', amountMinor: 1000 };
    await Idempotency.create({ scope: 'A', key: K3, requestHash: requestHash(busy), status: 'IN_PROGRESS' });
    const inProgress = await post(K3, busy);
    check('a key that is still IN_PROGRESS gives 409', inProgress.status === 409);

    // The server falls over right after claiming the key
    const K4 = crypto.randomUUID();
    const small = { fromId: 'A', toId: 'B', amountMinor: 1000 };
    crashNext = true;
    const crashed = await post(K4, small);
    check('a crash after the claim gives 500 and moves no money',
      crashed.status === 500 && same(await balances(), { A: 50000, B: 55000, C: 0 }));
    const retry = await post(K4, small);
    check('the retry with the same key goes through (key was freed)', retry.status === 201, `got ${retry.status}`);
    const rows = await Ledger.countDocuments({ fromId: 'A', idempotencyKey: K4 });
    check('and exactly one ledger row exists for that key', rows === 1, `${rows} row(s)`);

    const total = Object.values(await balances()).reduce((sum, b) => sum + b, 0);
    check('money is never created or lost (total still 105000)', total === 105000, `total ${total}`);
  } finally {
    server.closeAllConnections();
    await new Promise((resolve) => server.close(resolve));
    await stopDb();
  }
  console.log(`\n${results.filter(Boolean).length}/${results.length} checks passed`);
})();
