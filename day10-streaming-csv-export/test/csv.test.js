'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { Readable, Writable } = require('node:stream');
const { pipeline } = require('node:stream/promises');
const { escapeText, toCsv } = require('../csv');

const day = (n) => new Date(Date.UTC(2026, 0, n));

// Runs docs through toCsv and collects the text, even if the stream fails.
async function run(docs, opts) {
  let out = '';
  const sink = new Writable({ write(chunk, _e, cb) { out += chunk; cb(); } });
  let error = null;
  try {
    await pipeline(Readable.from(docs), toCsv(opts), sink);
  } catch (err) {
    error = err;
  }
  return { out, error, lines: out.trimEnd().split('\n') };
}

test('plain text is left alone', () => {
  assert.equal(escapeText('POS PURCHASE SHOPRITE'), 'POS PURCHASE SHOPRITE');
});

test('a comma, a quote or a newline gets the field quoted', () => {
  assert.equal(escapeText('Lekki, Lagos'), '"Lekki, Lagos"');
  assert.equal(escapeText('say "hi"'), '"say ""hi"""');
  assert.equal(escapeText('line1\nline2'), '"line1\nline2"');
});

test('a formula start is made harmless (CSV injection)', () => {
  for (const s of ['=HYPERLINK("http://x")', '+234', '-1+1', '@SUM(A1)']) {
    assert.ok(escapeText(s).replace(/^"/, '').startsWith("'"), s);
  }
});

test('3 rows: header, rows, trailer with count and sum', async () => {
  const docs = [
    { postedAt: day(1), narration: 'SALARY', amountMinor: 50000000 },
    { postedAt: day(2), narration: 'DSTV, monthly', amountMinor: -1850000 },
    { postedAt: day(3), narration: 'REFUND', amountMinor: 500 },
  ];
  const { lines, error } = await run(docs);
  assert.equal(error, null);
  assert.equal(lines[0], 'posted_at,narration,amount_minor');
  assert.equal(lines[2], '2026-01-02T00:00:00.000Z,"DSTV, monthly",-1850000');
  assert.equal(lines.length, 5);
  assert.equal(lines[4], '#TRAILER,3,48150500');
});

test('0 rows: just the header and #TRAILER,0,0', async () => {
  const { lines } = await run([]);
  assert.deepEqual(lines, ['posted_at,narration,amount_minor', '#TRAILER,0,0']);
});

test('failAt=2: the stream fails and there is no trailer', async () => {
  const docs = [1, 2, 3].map((n) => ({ postedAt: day(n), narration: 'X', amountMinor: n }));
  const { out, error } = await run(docs, { failAt: 2 });
  assert.match(error.message, /failAt 2/);
  assert.ok(!out.includes('#TRAILER'));
});

test('a decimal amount is refused, not written', async () => {
  const { error } = await run([{ postedAt: day(1), narration: 'X', amountMinor: 12.5 }]);
  assert.match(error.message, /whole kobo/);
});
