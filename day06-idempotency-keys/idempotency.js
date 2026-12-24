const crypto = require('node:crypto');
const { Idempotency } = require('./models');

// How long a claim is protected. Longer than your slowest normal transfer.
const LEASE_MS = 30_000;

// Same data, same fingerprint, whatever order the keys arrived in.
// JSON.stringify({a,b}) and JSON.stringify({b,a}) differ, so sort the keys first.
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).sort().map((k) => [k, canonical(value[k])]));
  }
  return value;
}

function requestHash(body) {
  return crypto.createHash('sha256').update(JSON.stringify(canonical(body))).digest('hex');
}

function leaseEnd(leaseMs) {
  return new Date(Date.now() + leaseMs);
}

// Take over a key whose worker died. Atomic: the filter only matches while the lease
// is still expired, and the update renews it, so only ONE takeover can match.
async function takeOver(existing, leaseMs = LEASE_MS) {
  return Idempotency.findOneAndUpdate(
    { _id: existing._id, status: 'IN_PROGRESS', lockedUntil: { $lt: new Date() } },
    { $set: { lockToken: crypto.randomUUID(), lockedUntil: leaseEnd(leaseMs) } },
    { returnDocument: 'after' },
  ).lean();
}

// Try to claim the key. One atomic insert: the unique index on { scope, key }
// lets exactly one request win. Everyone else gets E11000 and reads the winner's record.
// There is deliberately NO findOne before the insert: check-then-insert is a race.
async function claimKey({ scope, key, hash, leaseMs = LEASE_MS }) {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      const record = await Idempotency.create({
        scope, key, requestHash: hash, status: 'IN_PROGRESS',
        lockToken: crypto.randomUUID(), lockedUntil: leaseEnd(leaseMs),
      });
      return { claimed: true, record };
    } catch (err) {
      if (err.code !== 11000) throw err;
      const existing = await Idempotency.findOne({ scope, key }).lean();
      if (!existing) continue; // the winner released the key between our insert and our read

      const abandoned = existing.status === 'IN_PROGRESS'
        && existing.requestHash === hash
        && existing.lockedUntil && existing.lockedUntil < new Date();
      if (abandoned) {
        const taken = await takeOver(existing, leaseMs);
        if (taken) return { claimed: true, record: taken, takenOver: true };
        // Another request took it over first: report what it holds now
        const now = await Idempotency.findOne({ scope, key }).lean();
        if (now) return { claimed: false, record: now };
        continue;
      }
      return { claimed: false, record: existing };
    }
  }
  throw new Error('could not claim or read the idempotency key');
}

module.exports = { LEASE_MS, canonical, requestHash, takeOver, claimKey };
