const crypto = require('node:crypto');
const { Idempotency } = require('./models');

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

// Try to claim the key. One atomic insert: the unique index on { scope, key }
// lets exactly one request win. Everyone else gets E11000 and reads the winner's record.
// There is deliberately NO findOne before the insert: check-then-insert is a race.
async function claimKey({ scope, key, hash }) {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      const record = await Idempotency.create({ scope, key, requestHash: hash, status: 'IN_PROGRESS' });
      return { claimed: true, record };
    } catch (err) {
      if (err.code !== 11000) throw err;
      const existing = await Idempotency.findOne({ scope, key }).lean();
      if (existing) return { claimed: false, record: existing };
      // The winner released the key between our insert and our read: try again.
    }
  }
  throw new Error('could not claim or read the idempotency key');
}

module.exports = { canonical, requestHash, claimKey };
