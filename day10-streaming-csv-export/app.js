'use strict';
// The Express app. It doesn't know about Mongo: openCursor(accountId) gives it any
// readable stream of transaction documents, so tests can pass a fake one.
const express = require('express');
const { pipeline } = require('node:stream/promises');
const { toCsv } = require('./csv');
const memory = require('./memory');

function makeApp({ openCursor, summary }) {
  const app = express();

  app.get('/accounts/:id/statement.csv', async (req, res, next) => {
    const failAt = Number.parseInt(req.query.failAt, 10) || undefined;
    const cursor = openCursor(req.params.id);
    cursor.once('close', () => memory.log('cursor closed'));
    memory.begin();

    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', 'attachment; filename="statement.csv"');
    res.setHeader('Cache-Control', 'no-store');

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

  // A separate count and total, to check the CSV's trailer against.
  app.get('/accounts/:id/summary', async (req, res) => {
    res.json(await summary(req.params.id));
  });

  return app;
}

module.exports = { makeApp };
