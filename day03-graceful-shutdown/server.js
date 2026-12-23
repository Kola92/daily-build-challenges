const express = require('express');

const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.HOST || '127.0.0.1'; // local only by default; the container sets 0.0.0.0
const GRACEFUL = process.env.GRACEFUL !== '0'; // GRACEFUL=0 runs the broken version, with no shutdown handling
const STARTUP_MS = 3_000; // pretend start-up: connecting to the database, warming caches
const DRAIN_DELAY_MS = 5_000; // keep serving while load balancers notice we're leaving
const HARD_EXIT_MS = 20_000; // give up and exit if draining takes longer than this
const WORK_MS = 2_000; // how long /work takes, standing in for a slow request

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const log = (phase, extra = '') => console.log(`${phase} ${new Date().toISOString()}${extra ? ` ${extra}` : ''}`);

let ready = false;
let shuttingDown = false;

const app = express();

// Liveness: "is this process alive?" No database or other dependencies, ever.
app.get('/healthz', (_req, res) => res.sendStatus(200));

// Readiness: "send me traffic?" No during start-up, and no again once shutdown begins.
app.get('/readyz', (_req, res) => res.sendStatus(ready && !shuttingDown ? 200 : 503));

app.get('/work', async (_req, res) => {
  await sleep(WORK_MS);
  res.json({ ok: true });
});

const server = app.listen(PORT, HOST, () => {
  log('listening', `port ${PORT}`);
  setTimeout(() => {
    ready = true;
    log('ready');
  }, STARTUP_MS);
});

function shutdown(source) {
  if (shuttingDown) return; // a second signal changes nothing
  shuttingDown = true; // 1. readiness fails from this moment
  log('sigterm', `via ${source}`);

  // 4. Safety net: if draining hangs, exit anyway before the platform's SIGKILL
  setTimeout(() => {
    log('exit', 'forced after 20 s');
    process.exit(1);
  }, HARD_EXIT_MS).unref();

  // 2. Keep serving for a few seconds, because load balancers stop sending traffic late
  setTimeout(() => {
    log('draining');
    // 3. Stop accepting new connections. The callback runs once in-flight requests have finished.
    server.close(() => {
      log('closed');
      // A real app closes its database connections here
      log('exit');
      process.exit(0);
    });
    server.closeIdleConnections(); // don't wait for idle keep-alive sockets
  }, DRAIN_DELAY_MS);
}

function dieNow(source) {
  log('killed', `via ${source}, no graceful shutdown`);
  process.exit(1);
}

if (GRACEFUL) process.on('SIGTERM', () => shutdown('SIGTERM'));
// Without a SIGTERM handler, Linux kills the process at once: that's the broken case.
// Windows can't deliver SIGTERM to Node, so load.js sends a 'shutdown' message instead,
// and it runs exactly the same code.
process.on('message', (msg) => {
  if (msg === 'shutdown') (GRACEFUL ? shutdown : dieNow)('ipc message');
});
