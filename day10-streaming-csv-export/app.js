'use strict';
// The Express app. It doesn't know about Mongo: openCursor(accountId) gives it any
// readable stream of transaction documents, so tests can pass a fake one.
const express = require('express');
const { pipeline } = require('node:stream/promises');
const { HEADER, toCsv, toLine } = require('./csv');
const memory = require('./memory');

const CSV_HEADERS = {
  'Content-Type': 'text/csv; charset=utf-8',
  'Content-Disposition': 'attachment; filename="statement.csv"',
  'Cache-Control': 'no-store',
  'Referrer-Policy': 'no-referrer',   // the token in the URL must not leak to other sites
};

// tokens: from makeTokens(). If given, the export needs a valid single-use token.
// apiKeys: bearer key -> the account it may download (stand-in for real login).
function makeApp({ openCursor, summary, loadAll, tokens, apiKeys = {} }) {
  const app = express();

  // Step 1 of a browser download: an authenticated call that returns a short-lived link.
  app.post('/accounts/:id/statement-tokens', (req, res) => {
    const key = (req.get('authorization') || '').replace(/^Bearer /, '');
    if (!tokens || apiKeys[key] !== req.params.id) return res.status(401).json({ error: 'unauthorised' });
    const token = tokens.issue(req.params.id);
    res.json({ url: `/accounts/${req.params.id}/statement.csv?token=${token}`, expiresInSeconds: 60 });
  });

  app.get('/accounts/:id/statement.csv', async (req, res, next) => {
    if (tokens) {
      const problem = tokens.redeem(req.query.token, req.params.id);
      if (problem) return res.status(401).type('text').send(`download link ${problem}`);
    }
    const failAt = Number.parseInt(req.query.failAt, 10) || undefined;
    const cursor = openCursor(req.params.id);
    cursor.once('close', () => memory.log('cursor closed'));
    memory.begin();
    res.set(CSV_HEADERS);

    try {
      // pipeline obeys backpressure: when res is full it stops reading the cursor.
      await pipeline(cursor, toCsv({ failAt }), res);
      memory.log('download finished');
    } catch (err) {
      memory.log(`download stopped: ${err.code || err.message}`);
      if (!res.headersSent) return next(err);   // nothing sent yet: a normal 500
      res.destroy(err);                         // never res.end(): it would fake a complete file
    } finally {
      memory.end();
    }
  });

  // The naive version, only for the memory comparison: load everything, build one string.
  if (loadAll) {
    app.get('/accounts/:id/statement-naive.csv', async (req, res) => {
      memory.begin();
      try {
        const rows = await loadAll(req.params.id);          // every document in memory at once
        let sum = 0n;
        for (const t of rows) sum += BigInt(t.amountMinor);
        const body = HEADER + rows.map(toLine).join('') + `#TRAILER,${rows.length},${sum}\n`;
        res.set(CSV_HEADERS).send(body);                    // plus the whole file as one string
        await new Promise((ok) => res.on('close', ok));     // keep measuring until it's sent
        memory.log('naive download finished');
      } finally {
        memory.end();
      }
    });
  }

  // A separate count and total, to check the CSV's trailer against.
  app.get('/accounts/:id/summary', async (req, res) => {
    res.json(await summary(req.params.id));
  });

  return app;
}

module.exports = { makeApp };
