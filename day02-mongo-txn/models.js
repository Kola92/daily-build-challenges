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

module.exports = {
  Account: mongoose.model('Account', accountSchema),
  Ledger: mongoose.model('Ledger', ledgerSchema),
};
