// BROKEN ON PURPOSE for step 3. Don't use this anywhere.
// The balance is checked in JavaScript before the transaction, then debited without a condition.
const mongoose = require('mongoose');
const { Account, Ledger } = require('./models');

class InsufficientFunds extends Error {}
class InvalidTransfer extends Error {}

async function transfer({ fromId, toId, amountMinor, reference }) {
  if (!Number.isInteger(amountMinor) || amountMinor <= 0) {
    throw new InvalidTransfer('amount must be a positive whole number of kobo');
  }

  // The bug: read, check, then write later. Other transfers can change the balance in between.
  const account = await Account.findById(fromId);
  if (!account || account.balanceMinor < amountMinor) {
    throw new InsufficientFunds(`account ${fromId} cannot cover ${amountMinor} kobo`);
  }

  const session = await mongoose.startSession();
  try {
    await session.withTransaction(async () => {
      await Account.updateOne({ _id: fromId }, { $inc: { balanceMinor: -amountMinor } }, { session });
      await Account.updateOne({ _id: toId }, { $inc: { balanceMinor: amountMinor } }, { session });
      await Ledger.create([{ fromId, toId, amountMinor, reference }], { session });
    });
  } finally {
    await session.endSession();
  }
}

module.exports = { transfer, InsufficientFunds, InvalidTransfer };
