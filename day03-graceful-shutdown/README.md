# Day 03: zero-downtime shutdown (readiness, liveness, drain)

An Express server that can be stopped without dropping a request.

- `/healthz` (liveness): checks the process only, never a dependency, so a database blip can't restart every pod at once.
- `/readyz` (readiness): 503 during a 3 s warm-up and from the moment shutdown starts.
- On SIGTERM: fail readiness, keep serving for 5 s while load balancers catch up, then `server.close()` (no new connections, in-flight requests finish) and exit 0. Hard exit after 20 s.

Results from `load.js` (20 slow requests in flight when shutdown starts, plus 5 late arrivals during the drain):

- Graceful: 25 of 25 returned 200, `/readyz` went to 503 within 30 ms, clean exit.
- No shutdown handling (`GRACEFUL=0`): 20 requests cut mid-response (ECONNRESET), 5 refused.

## Run it

    npm install
    node load.js
    GRACEFUL=0 node load.js

Start the server with `node server.js`, not `npm start`: npm doesn't pass SIGTERM on to Node, so the graceful shutdown would never run and Kubernetes would kill the pod hard after 30 s.

Windows can't deliver SIGTERM to Node, so on Windows `load.js` triggers the same `shutdown()` through an IPC message. On Linux it sends a real SIGTERM.

## Kubernetes

`Dockerfile` and `deployment.yaml` show how it would run: startup, readiness and liveness probes, a 5 s preStop sleep, a 30 s grace period and rolling updates with `maxUnavailable: 0`. Every value has a comment explaining it. Not deployed here.
