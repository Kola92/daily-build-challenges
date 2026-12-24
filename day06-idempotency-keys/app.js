const express = require('express');
const mongoose = require('mongoose');
const { Account, Ledger, Idempotency } = require('./models');
const { requestHash, claimKey } = require('./idempotency');

// 8-4-4-4-12 hex characters, e.g. what crypto.randomUUID() makes
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function validate(body) {
  const { fromId, toId, amountMinor } = body ?? {};
  if (typeof fromId !== 'string' || fromId === '') return 'fromId is required';
  if (typeof toId !== 'string' || toId === '') return 'toId is required';
  if (fromId === toId) return 'fromId and toId must be different';
  if (!Number.isInteger(amountMinor) || amountMinor <= 0) return 'amountMinor must be a positive whole number of kobo';
  return null;
}

// Debit, credit and ledger row. Returns the answer for the client ({ code, body }).
async function moveMoney(session, { fromId, toId, amountMinor }, key) {
  const to = await Account.exists({ _id: toId }).session(session);
  if (!to) return { code: 404, body: { error: 'to_account_not_found' } };

  // The money check lives in the filter, so the check and the debit are one step
  const debit = await Account.updateOne(
    { _id: fromId, balanceMinor: { $gte: amountMinor } },
    { $inc: { balanceMinor: -amountMinor } },
    { session },
  );
  if (debit.matchedCount === 0) {
    const from = await Account.exists({ _id: fromId }).session(session);
    return from
      ? { code: 422, body: { error: 'insufficient_funds' } }
      : { code: 404, body: { error: 'from_account_not_found' } };
  }

  await Account.updateOne({ _id: toId }, { $inc: { balanceMinor: amountMinor } }, { session });
  const [entry] = await Ledger.create([{ fromId, toId, amountMinor, idempotencyKey: key }], { session });
  return { code: 201, body: { transferId: String(entry._id), fromId, toId, amountMinor } };
}

// The money AND the key's final answer are saved in ONE transaction: all or nothing.
async function runTransfer(record, transfer, key) {
  const session = await mongoose.startSession();
  try {
    let response;
    await session.withTransaction(async () => {
      // Fence first: if another request took the key over, stop before touching any money
      const held = await Idempotency.exists({ _id: record._id, status: 'IN_PROGRESS', lockToken: record.lockToken }).session(session);
      if (!held) throw new Error('lost the idempotency key mid-request');
      response = await moveMoney(session, transfer, key);
      const done = await Idempotency.updateOne(
        { _id: record._id, status: 'IN_PROGRESS', lockToken: record.lockToken },
        { $set: { status: 'COMPLETED', response } },
        { session },
      );
      if (done.matchedCount !== 1) throw new Error('lost the idempotency key mid-request');
    });
    return response;
  } finally {
    await session.endSession();
  }
}

// afterClaim is a test hook: check2.js uses it to fake a crash right after the claim
function createApp({ afterClaim = async () => {} } = {}) {
  const app = express();
  app.use(express.json());

  app.post('/transfers', async (req, res) => {
    const key = req.get('Idempotency-Key');
    if (!key || !UUID_RE.test(key)) {
      return res.status(400).json({ error: 'Idempotency-Key header must be a UUID' });
    }
    const problem = validate(req.body);
    if (problem) return res.status(400).json({ error: problem });

    const transfer = { fromId: req.body.fromId, toId: req.body.toId, amountMinor: req.body.amountMinor };
    const hash = requestHash(transfer);
    const { claimed, record } = await claimKey({ scope: transfer.fromId, key, hash });

    if (!claimed) {
      if (record.requestHash !== hash) {
        return res.status(422).json({ error: 'idempotency_key_reused_for_a_different_request' });
      }
      if (record.status === 'IN_PROGRESS') {
        return res.status(409).set('Retry-After', '1').json({ error: 'request_in_progress' });
      }
      return res.status(record.response.code).set('Idempotent-Replayed', 'true').json(record.response.body);
    }

    try {
      await afterClaim();
      const response = await runTransfer(record, transfer, key);
      return res.status(response.code).json(response.body);
    } catch (err) {
      // No final answer was saved, so free the key and let the next retry run it.
      // status: 'IN_PROGRESS' in the filter means a COMPLETED key is never deleted.
      await Idempotency.deleteOne({ _id: record._id, status: 'IN_PROGRESS', lockToken: record.lockToken });
      throw err;
    }
  });

  app.use((err, req, res, next) => {
    if (err.type === 'entity.parse.failed') return res.status(400).json({ error: 'body is not valid JSON' });
    console.error(`transfer failed: ${err.message}`);
    return res.status(500).json({ error: 'internal_error' });
  });

  return app;
}

module.exports = { createApp, runTransfer };
