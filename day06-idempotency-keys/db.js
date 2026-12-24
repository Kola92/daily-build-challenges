const mongoose = require('mongoose');
const { MongoMemoryReplSet } = require('mongodb-memory-server');
const { Account, Ledger, Idempotency } = require('./models');

// Starts a one-node replica set in memory (transactions need a replica set)
// and connects Mongoose to it. Returns a function that shuts everything down.
async function startDb() {
  const replSet = await MongoMemoryReplSet.create({
    replSet: { count: 1, storageEngine: 'wiredTiger' },
    instanceOpts: [{ launchTimeout: 60000 }],
  });
  await mongoose.connect(replSet.getUri());
  // Build the collections and unique indexes now, not inside a transaction
  await Promise.all([Account.init(), Ledger.init(), Idempotency.init()]);

  return async function stopDb() {
    await mongoose.disconnect();
    await replSet.stop();
  };
}

module.exports = { startDb };
