const { Outbox } = require('./models');

const MAX_ATTEMPTS = 5; // after this many failed sends, park the message as 'failed' for a human
const LEASE_MS = 30_000; // a message stuck in 'sending' this long is assumed abandoned by a crashed worker

// Atomically claim one message. Only one worker can win a given message,
// because the status change and the read happen in one findOneAndUpdate.
function claimNext(skipIds) {
  return Outbox.findOneAndUpdate(
    {
      $or: [
        { status: 'pending', _id: { $nin: skipIds } },
        { status: 'sending', claimedAt: { $lt: new Date(Date.now() - LEASE_MS) } },
      ],
    },
    { $set: { status: 'sending', claimedAt: new Date() }, $inc: { attempts: 1 } },
    { sort: { createdAt: 1 }, returnDocument: 'after' },
  );
}

// Sends every waiting message once. In production `send` calls the SMS provider,
// passing the reference so the provider can drop duplicates too.
async function drainOutbox(send) {
  const failedThisRun = []; // don't retry a failure in the same run, or a dead gateway loops forever
  let sent = 0;

  for (let msg = await claimNext(failedThisRun); msg; msg = await claimNext(failedThisRun)) {
    try {
      await send(msg.payload, msg.reference);
      await Outbox.updateOne({ _id: msg._id }, { $set: { status: 'sent', sentAt: new Date() } });
      sent += 1;
    } catch (err) {
      failedThisRun.push(msg._id);
      const status = msg.attempts >= MAX_ATTEMPTS ? 'failed' : 'pending';
      await Outbox.updateOne({ _id: msg._id }, { $set: { status } });
    }
  }
  return sent;
}

module.exports = { drainOutbox };
