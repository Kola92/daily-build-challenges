const mongoose = require('mongoose');

const accountSchema = new mongoose.Schema({
  _id: String, // e.g. 'A'
  balanceMinor: { type: Number, required: true, min: 0, validate: { validator: Number.isInteger } }, // kobo
});

const ledgerSchema = new mongoose.Schema(
  {
    fromId: { type: String, required: true },
    toId: { type: String, required: true },
    amountMinor: { type: Number, required: true },
    idempotencyKey: { type: String, required: true },
  },
  { timestamps: { createdAt: true, updatedAt: false } },
);
// Safety net: even if everything else failed, one key can only ever make one ledger row
ledgerSchema.index({ fromId: 1, idempotencyKey: 1 }, { unique: true });

// One record per (scope, key). Inserting it IS the lock: the unique index lets exactly one insert win.
const idempotencySchema = new mongoose.Schema({
  scope: { type: String, required: true }, // the account the key belongs to: keys are never global
  key: { type: String, required: true },
  requestHash: { type: String, required: true }, // fingerprint of the body, to catch a reused key
  status: { type: String, enum: ['IN_PROGRESS', 'COMPLETED'], required: true },
  response: { code: Number, body: mongoose.Schema.Types.Mixed }, // what we answered, for replays
  lockedUntil: Date, // the lease: after this time, another request may take the key over
  lockToken: String, // changes on every takeover, so a worker that lost the key can't finish or free it
  createdAt: { type: Date, default: Date.now, expires: 60 * 60 * 24 }, // MongoDB deletes it after 24 h
});
idempotencySchema.index({ scope: 1, key: 1 }, { unique: true });

module.exports = {
  Account: mongoose.model('Account', accountSchema),
  Ledger: mongoose.model('Ledger', ledgerSchema),
  Idempotency: mongoose.model('Idempotency', idempotencySchema),
};
