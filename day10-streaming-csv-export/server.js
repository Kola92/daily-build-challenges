'use strict';
// Starts MongoDB in memory, seeds 500,000 transactions, and serves the export.
// Run: node server.js     (ROWS=50000 node server.js for a quicker run)
// Then open http://localhost:3000 and press "Download statement".
const crypto = require('node:crypto');
const path = require('node:path');
const express = require('express');
const { connect, seed, summary, openCursor, loadAll } = require('./db');
const { makeApp } = require('./app');
const { makeTokens } = require('./tokens');
const memory = require('./memory');

const ACCOUNT = 'ACC-0001';
const ROWS = Number(process.env.ROWS || 500000);
const PORT = Number(process.env.PORT || 3000);
// In production the secret comes from a secret store. A random one per start is fine here.
const SECRET = process.env.STATEMENT_SECRET || crypto.randomBytes(32);

(async () => {
  await connect();
  const t = Date.now();
  await seed(ACCOUNT, ROWS);
  await seed('ACC-0002', 1000);   // another account, so the filter matters
  memory.log(`seeded ${ROWS} rows for ${ACCOUNT} in ${((Date.now() - t) / 1000).toFixed(1)} s`);

  const app = makeApp({
    openCursor,
    summary,
    loadAll,
    tokens: makeTokens({ secret: SECRET }),
    apiKeys: { 'demo-kola': ACCOUNT },   // stand-in for a real login session
  });
  app.use(express.static(path.join(__dirname, 'public')));

  app.listen(PORT, () => {
    memory.log(`rss at rest ${memory.rss().toFixed(1)} MB`);
    memory.log(`ready: open http://localhost:${PORT} and press "Download statement"`);
  });
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
