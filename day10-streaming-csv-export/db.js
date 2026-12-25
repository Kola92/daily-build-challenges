'use strict';
// An in-memory MongoDB, the Txn model, and a seed of fictional KolaBank transactions.
const mongoose = require('mongoose');
const { MongoMemoryServer } = require('mongodb-memory-server');

const txnSchema = new mongoose.Schema({
  accountId: { type: String, required: true },
  postedAt: { type: Date, required: true },
  narration: { type: String, required: true },
  amountMinor: { type: Number, required: true }, // whole kobo
});
txnSchema.index({ accountId: 1, postedAt: 1, _id: 1 }); // matches the export's filter + sort
const Txn = mongoose.model('Txn', txnSchema);

const NARRATIONS = [
  'POS PURCHASE SHOPRITE IKEJA',
  'TRANSFER TO ADA OBI, LEKKI',        // comma: must be quoted
  'NIP "FAST" REVERSAL',                // quotes: must be doubled
  '=HYPERLINK("http://evil.example")',  // formula: must be neutralised
  'SALARY DECEMBER',
  'AIRTIME TOPUP',
  'DSTV SUBSCRIPTION',
  'ATM WITHDRAWAL OGBA',
];

async function connect() {
  const mongod = await MongoMemoryServer.create({ instance: { launchTimeout: 60000 } });
  await mongoose.connect(mongod.getUri());
  await Txn.syncIndexes();
  return mongod;
}

// Same numbers every run, so the totals are the same on your laptop and mine.
// mulberry32: a tiny, well-mixed random generator. (A plain LCG's low bits repeat
// with a short period, which made almost every narration the same.)
function makeRandom(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;   // 0 <= r < 1
  };
}

async function seed(accountId, count, batch = 10000) {
  const random = makeRandom(12345);
  const t0 = Date.UTC(2025, 0, 1);
  for (let i = 0; i < count; i += batch) {
    const docs = [];
    for (let j = i; j < Math.min(i + batch, count); j += 1) {
      docs.push({
        accountId,
        postedAt: new Date(t0 + j * 60000),                              // one a minute
        narration: NARRATIONS[Math.floor(random() * NARRATIONS.length)],
        amountMinor: Math.floor(random() * 10000001) - 5000000,          // -50,000 to +50,000 naira
      });
    }
    await Txn.collection.insertMany(docs, { ordered: false }); // raw driver: fast
  }
}

async function summary(accountId) {
  const [r] = await Txn.aggregate([
    { $match: { accountId } },
    { $group: { _id: null, count: { $sum: 1 }, sum: { $sum: '$amountMinor' } } },
  ]);
  return { count: r ? r.count : 0, sum: r ? String(r.sum) : '0' };
}

function openCursor(accountId) {
  return Txn.find({ accountId })
    .sort({ postedAt: 1, _id: 1 })
    .lean()
    .cursor({ batchSize: 1000 });   // fetches 1,000 documents at a time from Mongo
}

module.exports = { Txn, connect, seed, summary, openCursor };

// Naive version, only for the memory comparison: the whole result in memory at once.
function loadAll(accountId) {
  return Txn.find({ accountId }).sort({ postedAt: 1, _id: 1 }).lean();
}
module.exports.loadAll = loadAll;
