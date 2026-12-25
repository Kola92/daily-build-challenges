'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { makeTokens } = require('../tokens');

function setup() {
  let clock = 1_000_000;
  const tokens = makeTokens({ secret: 'test-secret', ttlMs: 60_000, now: () => clock });
  return { tokens, tick: (ms) => { clock += ms; } };
}

test('a fresh token works once, then never again', () => {
  const { tokens } = setup();
  const t = tokens.issue('ACC-0001');
  assert.equal(tokens.redeem(t, 'ACC-0001'), null);
  assert.equal(tokens.redeem(t, 'ACC-0001'), 'already used');
});

test('a token expires after 60 seconds', () => {
  const { tokens, tick } = setup();
  const t = tokens.issue('ACC-0001');
  tick(60_001);
  assert.equal(tokens.redeem(t, 'ACC-0001'), 'expired');
});

test('a token for one account cannot download another', () => {
  const { tokens } = setup();
  assert.equal(tokens.redeem(tokens.issue('ACC-0001'), 'ACC-0002'), 'for another account');
});

test('changing the claims breaks the signature', () => {
  const { tokens } = setup();
  const [, sig] = tokens.issue('ACC-0001').split('.');
  const forged = Buffer.from(JSON.stringify({ acc: 'ACC-0001', exp: 9e15, jti: 'x' })).toString('base64url');
  assert.equal(tokens.redeem(`${forged}.${sig}`, 'ACC-0001'), 'bad signature');
});

test('a token signed with another secret is refused', () => {
  const other = makeTokens({ secret: 'someone-else' });
  const { tokens } = setup();
  assert.equal(tokens.redeem(other.issue('ACC-0001'), 'ACC-0001'), 'bad signature');
});

test('no token at all is refused', () => {
  const { tokens } = setup();
  assert.equal(tokens.redeem(undefined, 'ACC-0001'), 'missing or malformed');
});
