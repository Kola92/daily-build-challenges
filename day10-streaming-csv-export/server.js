'use strict';
// Starts MongoDB in memory, seeds 500,000 transactions, and serves the export.
// Run: node server.js     (ROWS=50000 node server.js for a quicker run)
const { connect, seed, summary, openCursor, loadAll } = require('./db');
const { makeApp } = require('./app');
const memory = require('./memory');

const ACCOUNT = 'ACC-0001';
const ROWS = Number(process.env.ROWS || 500000);
const PORT = Number(process.env.PORT || 3000);

(async () => {
  await connect();
  const t = Date.now();
  await seed(ACCOUNT, ROWS);
  await seed('ACC-0002', 1000);   // another account, so the filter matters
  memory.log(`seeded ${ROWS} rows for ${ACCOUNT} in ${((Date.now() - t) / 1000).toFixed(1)} s`);

  makeApp({ openCursor, summary, loadAll }).listen(PORT, () => {
    memory.log(`rss at rest ${memory.rss().toFixed(1)} MB`);
    memory.log(`ready: http://localhost:${PORT}/accounts/${ACCOUNT}/statement.csv`);
  });
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
