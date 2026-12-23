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
    reference: { type: String, required: true, unique: true }, // one ledger row per transfer, ever
  },
  { timestamps: { createdAt: true, updatedAt: false } },
);

// Messages waiting to be sent. Written in the same transaction as the transfer,
// sent later by a worker, never from inside the transaction.
const outboxSchema = new mongoose.Schema(
  {
    kind: { type: String, required: true }, // 'sms'
    reference: { type: String, required: true, unique: true }, // one message per transfer
    payload: { type: Object, required: true },
    status: { type: String, enum: ['pending', 'sending', 'sent', 'failed'], default: 'pending', index: true },
    attempts: { type: Number, default: 0 },
    claimedAt: Date,
    sentAt: Date,
  },
  { timestamps: { createdAt: true, updatedAt: false } },
);

module.exports = {
  Account: mongoose.model('Account', accountSchema),
  Ledger: mongoose.model('Ledger', ledgerSchema),
  Outbox: mongoose.model('Outbox', outboxSchema),
};
