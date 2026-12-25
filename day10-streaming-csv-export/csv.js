'use strict';
// Turns transaction documents into CSV lines, one at a time, with a trailer row.
const { Transform } = require('node:stream');

const HEADER = 'posted_at,narration,amount_minor\n';
// Excel runs a cell that starts with one of these as a formula (CSV injection).
const FORMULA_START = /^[=+\-@\t\r]/;

function escapeText(value) {
  let s = value == null ? '' : String(value);
  if (FORMULA_START.test(s)) s = `'${s}`;              // a leading ' makes Excel show it as text
  if (/[",\r\n]/.test(s)) s = `"${s.replace(/"/g, '""')}"`; // quote it, double any quotes inside
  return s;
}

function toLine(t) {
  if (!Number.isSafeInteger(t.amountMinor)) {
    throw new Error(`amountMinor must be whole kobo, got ${t.amountMinor}`);
  }
  // Only narration is free text. Date and amount are ours, so they are never escaped:
  // a refund of -500 must stay -500, not '-500.
  return `${t.postedAt.toISOString()},${escapeText(t.narration)},${t.amountMinor}\n`;
}

// An object-mode Transform: documents in, CSV text out.
// failAt: throw at that row number, to test the mid-stream error path.
function toCsv({ failAt } = {}) {
  let rows = 0;
  let sum = 0n; // BigInt: a big statement's total can pass 2^53 kobo
  const stream = new Transform({
    writableObjectMode: true,
    transform(t, _enc, cb) {
      rows += 1;
      if (failAt && rows === failAt) return cb(new Error(`failAt ${failAt}`));
      try {
        const line = toLine(t);
        sum += BigInt(t.amountMinor);
        return cb(null, line);
      } catch (err) {
        return cb(err);
      }
    },
    flush(cb) {
      // Only reached when every row went through. A failed stream never gets a trailer.
      cb(null, `#TRAILER,${rows},${sum}\n`);
    },
  });
  stream.push(HEADER);
  return stream;
}

module.exports = { HEADER, escapeText, toLine, toCsv };
