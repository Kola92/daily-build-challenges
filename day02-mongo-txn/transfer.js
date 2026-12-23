const mongoose = require('mongoose');
const { Account, Ledger, Outbox } = require('./models');

class InsufficientFunds extends Error {}
class InvalidTransfer extends Error {}

function formatNaira(minor) {
  return `₦${(minor / 100).toFixed(2)}`;
}

async function transfer({ fromId, toId, amountMinor, reference }, { failAfterDebit = false, onAttempt } = {}) {
  // 1. Reject bad input before touching the database
  if (!Number.isInteger(amountMinor) || amountMinor <= 0) {
    throw new InvalidTransfer('amount must be a positive whole number of kobo');
  }
  if (fromId === toId) throw new InvalidTransfer('cannot transfer to the same account');

  const session = await mongoose.startSession();
  try {
    let entry;
    // 2. Everything inside this callback commits together or not at all.
    //    withTransaction may run the callback more than once, so no SMS or API calls in here.
    await session.withTransaction(
      async () => {
        if (onAttempt) onAttempt(); // test hook: counts how many times this callback runs

        // 3. Debit, with the balance check inside the filter: check and write are one step
        const from = await Account.findOneAndUpdate(
          { _id: fromId, balanceMinor: { $gte: amountMinor } },
          { $inc: { balanceMinor: -amountMinor } },
          { session },
        );
        if (!from) throw new InsufficientFunds(`account ${fromId} cannot cover ${amountMinor} kobo`);

        if (failAfterDebit) throw new Error('simulated crash after the debit');

        // 4. Credit. If the receiver doesn't exist, throw so the debit rolls back
        const credited = await Account.updateOne({ _id: toId }, { $inc: { balanceMinor: amountMinor } }, { session });
        if (credited.matchedCount !== 1) throw new InvalidTransfer(`account ${toId} not found`);

        // 5. The ledger row, in the same transaction
        [entry] = await Ledger.create([{ fromId, toId, amountMinor, reference }], { session });

        // 6. The SMS is only written down here, in the same transaction. A worker sends it after commit.
        await Outbox.create([{
          kind: 'sms',
          reference,
          payload: { to: fromId, text: `Debit alert: ${formatNaira(amountMinor)} sent to ${toId}. Ref ${reference}` },
        }], { session });
      },
      { readConcern: { level: 'snapshot' }, writeConcern: { w: 'majority' } },
    );
    return entry;
  } finally {
    // 7. Always give the session back, success or failure
    await session.endSession();
  }
}

module.exports = { transfer, InsufficientFunds, InvalidTransfer };
