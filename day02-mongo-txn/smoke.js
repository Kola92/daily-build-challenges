const mongoose = require('mongoose');
const { MongoMemoryReplSet } = require('mongodb-memory-server');

async function main() {
  // A one-node replica set: transactions don't work on a plain standalone mongod
  const replSet = await MongoMemoryReplSet.create({ replSet: { count: 1, storageEngine: 'wiredTiger' }, instanceOpts: [{ launchTimeout: 60000 }] });
  await mongoose.connect(replSet.getUri());

  const Account = mongoose.model('Account', new mongoose.Schema({
    name: String,
    balanceMinor: Number, // money in kobo, always a whole number
  }));
  await Account.create([
    { name: 'A', balanceMinor: 1_000_000 }, // ₦10,000
    { name: 'B', balanceMinor: 0 },
  ]);

  const session = await mongoose.startSession();
  try {
    await session.withTransaction(async () => {
      await Account.updateOne({ name: 'A' }, { $inc: { balanceMinor: -50_000 } }, { session });
      throw new Error('crash after the debit, before the credit');
    });
  } catch (err) {
    console.log('transaction aborted:', err.message);
  } finally {
    await session.endSession();
  }

  const a = await Account.findOne({ name: 'A' });
  console.log('A balance after the crash (kobo):', a.balanceMinor);

  await mongoose.disconnect();
  await replSet.stop();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
