const { startDb } = require('./db');
const { Account, Ledger } = require('./models');

// Which transfer to test: the real one by default, or another file via TRANSFER_IMPL
const impl = process.env.TRANSFER_IMPL || './transfer';
const { transfer, InsufficientFunds } = require(impl);

function report(name, ok, detail = '') {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : `: ${detail}`}`);
}

async function main() {
  const stopDb = await startDb();
  try {
    // A has ₦10,000, so only 20 transfers of ₦500 can ever succeed
    await Account.create([{ _id: 'A', balanceMinor: 1_000_000 }, { _id: 'B', balanceMinor: 0 }]);

    // Fire all 50 at the same moment, like 50 taps arriving together
    const started = Date.now();
    const results = await Promise.allSettled(
      Array.from({ length: 50 }, (_, i) =>
        transfer({ fromId: 'A', toId: 'B', amountMinor: 50_000, reference: `p${i}` })),
    );
    const ms = Date.now() - started;

    const ok = results.filter((r) => r.status === 'fulfilled').length;
    const insufficient = results.filter((r) => r.status === 'rejected' && r.reason instanceof InsufficientFunds).length;
    const other = results.filter((r) => r.status === 'rejected' && !(r.reason instanceof InsufficientFunds));

    const a = (await Account.findById('A')).balanceMinor;
    const b = (await Account.findById('B')).balanceMinor;
    const rows = await Ledger.countDocuments();

    console.log(`using ${impl}: ${ok} succeeded, ${insufficient} insufficient funds, ${other.length} other errors, ${ms} ms`);
    report('exactly 20 transfers succeeded', ok === 20, `${ok} succeeded`);
    report('the other 30 got InsufficientFunds', insufficient === 30, `${insufficient} did`);
    report('no other errors', other.length === 0, other[0] && `${other[0].reason.name}: ${other[0].reason.message}`);
    report('A ends at 0 and never goes negative', a === 0, `A is ${a}`);
    report('B ends at 1000000 kobo', b === 1_000_000, `B is ${b}`);
    report('ledger has 20 rows', rows === 20, `${rows} rows`);
    report('total money unchanged at 1000000 kobo', a + b === 1_000_000, `total is ${a + b}`);
  } finally {
    await stopDb();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
