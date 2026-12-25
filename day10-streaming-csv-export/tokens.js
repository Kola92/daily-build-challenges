'use strict';
// Short-lived, single-use download links.
// A token is base64url(JSON claims) + "." + base64url(HMAC-SHA256 signature).
const crypto = require('node:crypto');

const b64 = (data) => Buffer.from(data).toString('base64url');

function makeTokens({ secret, ttlMs = 60_000, now = Date.now }) {
  const used = new Map(); // jti -> expiry. One server only: with several, keep this in Redis.

  const sign = (data) => crypto.createHmac('sha256', secret).update(data).digest();

  function issue(accountId) {
    const claims = { acc: accountId, exp: now() + ttlMs, jti: crypto.randomUUID() };
    const payload = b64(JSON.stringify(claims));
    return `${payload}.${b64(sign(payload))}`;
  }

  // Returns null if the token is good (and uses it up), or the reason it isn't.
  function redeem(token, accountId) {
    const [payload, sig] = String(token || '').split('.');
    if (!payload || !sig) return 'missing or malformed';
    const given = Buffer.from(sig, 'base64url');
    const expected = sign(payload);
    // timingSafeEqual: a normal === leaks, through timing, how many bytes matched
    if (given.length !== expected.length || !crypto.timingSafeEqual(given, expected)) return 'bad signature';
    let claims;
    try {
      claims = JSON.parse(Buffer.from(payload, 'base64url').toString('utf8'));
    } catch {
      return 'missing or malformed';
    }
    if (claims.acc !== accountId) return 'for another account';
    if (now() > claims.exp) return 'expired';
    for (const [jti, exp] of used) if (exp < now()) used.delete(jti); // forget old ones
    if (used.has(claims.jti)) return 'already used';
    used.set(claims.jti, claims.exp);
    return null;
  }

  return { issue, redeem };
}

module.exports = { makeTokens };
