const express = require('express');
const { Ledger } = require('./models');
const { transfer, InsufficientFunds, InvalidTransfer } = require('./transfer');

// The response body is built from the ledger row, so a replay can rebuild it exactly
function toBody(entry) {
  return {
    transferId: String(entry._id),
    reference: entry.reference,
    fromId: entry.fromId,
    toId: entry.toId,
    amountMinor: entry.amountMinor,
    createdAt: entry.createdAt.toISOString(),
  };
}

function isDuplicateKey(err) {
  return Boolean(err) && (err.code === 11000 || (err.writeErrors || []).some((e) => e.code === 11000));
}

// If this reference was already used, answer from the ledger and return true
async function replay(request, res) {
  const existing = await Ledger.findOne({ reference: request.reference }).lean();
  if (!existing) return false;

  const sameTransfer = existing.fromId === request.fromId
    && existing.toId === request.toId
    && existing.amountMinor === request.amountMinor;
  if (!sameTransfer) {
    res.status(409).json({ error: 'reference already used for a different transfer' });
    return true;
  }
  res.set('Idempotent-Replayed', 'true').status(200).json(toBody(existing));
  return true;
}

function createApp() {
  const app = express();
  app.use(express.json());

  app.post('/transfers', async (req, res) => {
    const { fromId, toId, amountMinor, reference } = req.body ?? {};
    if (typeof reference !== 'string' || reference.length < 1 || reference.length > 64) {
      return res.status(400).json({ error: 'reference must be a string of 1 to 64 characters' });
    }
    if (typeof fromId !== 'string' || typeof toId !== 'string') {
      return res.status(400).json({ error: 'fromId and toId must be strings' });
    }
    const request = { fromId, toId, amountMinor, reference };

    try {
      // 1. Seen this reference before? Answer from the ledger, move no money
      if (await replay(request, res)) return;

      // 2. New reference: do the transfer
      const entry = await transfer(request);
      return res.status(201).json(toBody(entry));
    } catch (err) {
      // 3. Two requests with the same reference raced: the unique index let only one commit.
      //    The loser's transaction rolled back, so answer it with the winner's result.
      if (isDuplicateKey(err) && await replay(request, res)) return;

      if (err instanceof InvalidTransfer) return res.status(400).json({ error: err.message });
      if (err instanceof InsufficientFunds) return res.status(422).json({ error: err.message });
      console.error(err);
      return res.status(500).json({ error: 'internal error' });
    }
  });

  return app;
}

module.exports = { createApp };
