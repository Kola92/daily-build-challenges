const mongoose = require('mongoose');
const { MongoMemoryReplSet } = require('mongodb-memory-server');
const { Account, Ledger, Outbox } = require('./models');

// Starts a one-node replica set in memory and connects Mongoose to it.
// Returns a function that shuts everything down again.
async function startDb() {
  const replSet = await MongoMemoryReplSet.create({
    replSet: { count: 1, storageEngine: 'wiredTiger' },
    instanceOpts: [{ launchTimeout: 60000 }],
  });
  await mongoose.connect(replSet.getUri());
  // Create the collections and the unique indexes up front,
  // so nothing has to be created inside a transaction
  await Promise.all([Account.init(), Ledger.init(), Outbox.init()]);

  return async function stopDb() {
    await mongoose.disconnect();
    await replSet.stop();
  };
}

module.exports = { startDb };
