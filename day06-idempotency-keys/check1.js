// Step 1 check: claiming a key is atomic, scoped, and the fingerprint ignores key order.
const { startDb } = require('./db');
const { Idempotency } = require('./models');
const { requestHash, claimKey } = require('./idempotency');

const results = [];
function check(label, ok, detail = '') {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${label}${detail ? `  (${detail})` : ''}`);
}

(async () => {
  const stopDb = await startDb();
  try {
    const KEY = '6f1c2d3e-4b5a-4c6d-8e7f-9a0b1c2d3e4f';

    const h1 = requestHash({ fromId: 'A', toId: 'B', amountMinor: 50000 });
    const h2 = requestHash({ amountMinor: 50000, toId: 'B', fromId: 'A' });
    const h3 = requestHash({ fromId: 'A', toId: 'B', amountMinor: 50001 });
    check('same body in a different key order gives the same fingerprint', h1 === h2);
    check('a different amount gives a different fingerprint', h1 !== h3);

    const first = await claimKey({ scope: 'A', key: KEY, hash: h1 });
    const second = await claimKey({ scope: 'A', key: KEY, hash: h1 });
    check('the first claim wins', first.claimed === true && first.record.status === 'IN_PROGRESS');
    check('a second claim loses and reads the first record',
      second.claimed === false && String(second.record._id) === String(first.record._id));

    const otherAccount = await claimKey({ scope: 'C', key: KEY, hash: h1 });
    check('the same key on another account is a separate claim', otherAccount.claimed === true);

    // 10 requests race for one new key at the same moment
    const RACE_KEY = '0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d';
    const outcomes = await Promise.all(
      Array.from({ length: 10 }, () => claimKey({ scope: 'A', key: RACE_KEY, hash: h1 })),
    );
    const winners = outcomes.filter((o) => o.claimed).length;
    check('10 parallel claims: exactly one wins', winners === 1, `${winners} winner(s)`);
    const rows = await Idempotency.countDocuments({ scope: 'A', key: RACE_KEY });
    check('and exactly one record exists', rows === 1, `${rows} record(s)`);
  } finally {
    await stopDb();
  }
  console.log(`\n${results.filter(Boolean).length}/${results.length} checks passed`);
})();
