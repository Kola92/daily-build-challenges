const { startDb } = require('./db');
const { Account, Ledger } = require('./models');
const { transfer, InsufficientFunds, InvalidTransfer } = require('./transfer');

function report(name, ok, detail = '') {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : `: ${detail}`}`);
}

async function balances() {
  const a = await Account.findById('A');
  const b = await Account.findById('B');
  return { A: a.balanceMinor, B: b.balanceMinor };
}

async function expectError(name, ErrorClass, fn, before) {
  try {
    await fn();
    report(name, false, 'no error thrown');
  } catch (err) {
    const after = await balances();
    const same = after.A === before.A && after.B === before.B;
    report(name, err instanceof ErrorClass && same,
      `${err.constructor.name}: ${err.message}; balances ${JSON.stringify(before)} -> ${JSON.stringify(after)}`);
  }
}

async function main() {
  const stopDb = await startDb();
  try {
    await Account.create([{ _id: 'A', balanceMinor: 1_000_000 }, { _id: 'B', balanceMinor: 0 }]);

    await transfer({ fromId: 'A', toId: 'B', amountMinor: 50_000, reference: 't1' });
    let now = await balances();
    report('valid transfer moves 500 naira', now.A === 950_000 && now.B === 50_000, JSON.stringify(now));
    report('ledger has 1 row', (await Ledger.countDocuments()) === 1, `${await Ledger.countDocuments()} rows`);

    await expectError('insufficient funds rejected, nothing moves', InsufficientFunds,
      () => transfer({ fromId: 'A', toId: 'B', amountMinor: 5_000_000, reference: 't2' }), now);

    await expectError('crash after the debit leaves balances unchanged', Error,
      () => transfer({ fromId: 'A', toId: 'B', amountMinor: 50_000, reference: 't3' }, { failAfterDebit: true }), now);

    await expectError('half-kobo amount rejected', InvalidTransfer,
      () => transfer({ fromId: 'A', toId: 'B', amountMinor: 0.5, reference: 't4' }), now);

    await expectError('unknown receiver rejected, debit rolled back', InvalidTransfer,
      () => transfer({ fromId: 'A', toId: 'ZZZ', amountMinor: 10_000, reference: 't5' }), now);

    now = await balances();
    const total = now.A + now.B;
    report('total money unchanged at 1000000 kobo', total === 1_000_000, `total is ${total}`);
    report('still exactly 1 ledger row', (await Ledger.countDocuments()) === 1, `${await Ledger.countDocuments()} rows`);
  } finally {
    await stopDb();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
