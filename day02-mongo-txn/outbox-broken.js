// BROKEN ON PURPOSE for step 5. Don't use this anywhere.
// It reads a pending message, sends it, then marks it sent.
// Nothing stops two workers picking the same message, and a failed send just throws.
const { Outbox } = require('./models');

async function drainOutbox(send) {
  let sent = 0;
  for (
    let msg = await Outbox.findOne({ status: 'pending' }).sort({ createdAt: 1 });
    msg;
    msg = await Outbox.findOne({ status: 'pending' }).sort({ createdAt: 1 })
  ) {
    await send(msg.payload, msg.reference);
    await Outbox.updateOne({ _id: msg._id }, { $set: { status: 'sent', sentAt: new Date() } });
    sent += 1;
  }
  return sent;
}

module.exports = { drainOutbox };
