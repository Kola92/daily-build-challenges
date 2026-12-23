const { fork } = require('node:child_process');
const http = require('node:http');
const path = require('node:path');
const readline = require('node:readline');

const PORT = 3030;
const GRACEFUL = process.env.GRACEFUL !== '0';
const useIpc = process.platform === 'win32'; // Windows can't send SIGTERM to Node
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// One request on its own fresh connection. Resolves with { status } or { error }, never throws.
function get(pathname) {
  return new Promise((resolve) => {
    const req = http.get({ host: '127.0.0.1', port: PORT, path: pathname, agent: false }, (res) => {
      res.resume();
      res.on('end', () => resolve({ status: res.statusCode }));
      res.on('error', (err) => resolve({ error: err.code || err.message }));
    });
    req.on('error', (err) => resolve({ error: err.code || err.message }));
    req.setTimeout(10_000, () => req.destroy(new Error('TIMEOUT')));
  });
}

function summarise(results) {
  const counts = {};
  for (const r of results) {
    const key = r.status ? String(r.status) : r.error;
    counts[key] = (counts[key] || 0) + 1;
  }
  return Object.entries(counts).map(([k, n]) => `${n} x ${k}`).join(', ');
}

function report(name, ok, detail) {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ` (${detail})` : ''}`);
}

async function main() {
  console.log(`Testing ${GRACEFUL ? 'the graceful server' : 'the server with NO shutdown handling'}, shutdown via ${useIpc ? 'IPC message (Windows)' : 'SIGTERM'}\n`);

  const server = fork(path.join(__dirname, 'server.js'), [], {
    env: { ...process.env, PORT: String(PORT), GRACEFUL: GRACEFUL ? '1' : '0' },
    stdio: ['ignore', 'pipe', 'inherit', 'ipc'],
  });
  const seen = {}; // phase -> time we first saw it
  readline.createInterface({ input: server.stdout }).on('line', (line) => {
    console.log(`  server | ${line}`);
    const phase = line.split(' ')[0];
    if (!seen[phase]) seen[phase] = Date.now();
  });
  let gone = false;
  const exited = new Promise((resolve) => server.on('exit', (code, signal) => {
    gone = true;
    resolve(code ?? signal); // a process killed by a signal has no exit code, only the signal's name
  }));

  // Wait until the server says it's ready
  for (let i = 0; i < 300; i += 1) {
    if ((await get('/readyz')).status === 200) break;
    await sleep(50);
  }

  // Watch /healthz and /readyz every 20 ms for the rest of the test
  const samples = [];
  let watching = true;
  (async () => {
    while (watching) {
      const t = Date.now();
      const [h, r] = await Promise.all([get('/healthz'), get('/readyz')]);
      samples.push({ t, healthz: h.status || h.error, readyz: r.status || r.error });
      await sleep(20);
    }
  })();

  // 20 slow requests in flight, then the shutdown signal 1 second later
  const inFlight = Promise.all(Array.from({ length: 20 }, () => get('/work')));
  await sleep(1_000);
  const signalAt = Date.now();
  if (useIpc) server.send('shutdown');
  else server.kill('SIGTERM');

  // 5 more requests 2 seconds later, like a load balancer that hasn't caught up yet
  await sleep(2_000);
  const late = Promise.all(Array.from({ length: 5 }, () => get('/work')));

  // Once draining starts (or the process is gone), a new request must be refused, not left hanging
  while (!seen.draining && !gone) await sleep(20);
  await sleep(50);
  const afterDraining = await get('/work');

  const inFlightResults = await inFlight;
  const lateResults = await late;
  const exitCode = await exited;
  watching = false;
  await sleep(50);

  const firstDown = samples.find((s) => typeof s.healthz !== 'number');
  const whileUp = samples.filter((s) => !firstDown || s.t < firstDown.t);
  const firstNotReady = samples.find((s) => s.t >= signalAt && s.readyz === 503);
  const flipMs = firstNotReady ? firstNotReady.t - signalAt : null;

  console.log('');
  report('all 20 in-flight requests returned 200', inFlightResults.every((r) => r.status === 200), summarise(inFlightResults));
  report('all 5 late requests during the drain returned 200', lateResults.every((r) => r.status === 200), summarise(lateResults));
  report('a request after draining is refused, not left hanging', afterDraining.error === 'ECONNREFUSED', afterDraining.error || afterDraining.status);
  report('/healthz stayed 200 while the server was up', whileUp.length > 0 && whileUp.every((s) => s.healthz === 200));
  report('/readyz flipped to 503 within 100 ms of the signal', flipMs !== null && flipMs <= 100, flipMs === null ? 'never flipped' : `${flipMs} ms`);
  report('server exited cleanly with code 0', exitCode === 0, `exit code ${exitCode}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
