'use strict';
// Logs the process's memory (RSS) every second while at least one download runs.
const MB = 1024 * 1024;
let active = 0;
let timer = null;
let start = 0;
let peak = 0;

const rss = () => process.memoryUsage().rss / MB;
const stamp = () => new Date().toISOString().slice(11, 23);
const log = (msg) => console.log(`[${stamp()}] ${msg}`);

function begin() {
  active += 1;
  if (timer) return;
  start = rss();
  peak = start;
  timer = setInterval(() => {
    const now = rss();
    peak = Math.max(peak, now);
    log(`rss ${now.toFixed(1)} MB  (start ${start.toFixed(1)}, peak ${peak.toFixed(1)}, +${(peak - start).toFixed(1)})`);
  }, 1000).unref();
}

function end() {
  active -= 1;
  if (active > 0 || !timer) return;
  clearInterval(timer);
  timer = null;
  log(`downloads done. peak rss ${peak.toFixed(1)} MB, +${(peak - start).toFixed(1)} MB over start`);
}

module.exports = { begin, end, log, rss };
