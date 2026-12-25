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
};

function makeApp({ openCursor, summary, loadAll }) {
  const app = express();

  app.get('/accounts/:id/statement.csv', async (req, res, next) => {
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
