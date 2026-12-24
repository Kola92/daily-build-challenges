# Day 07: multi-window burn-rate SLO alerts

Alerts on how fast the error budget is being spent, not on a raw error rate. Python standard library only.

## How it works

- **SLO 99.9% over 30 days:** 0.1% of requests may fail. Burn rate = error rate ÷ 0.1%.
- **Three rules**, each needing both its long and short window over the line:
  - fast-burn: 1 h and 5 min above 14.4, page
  - slow-burn: 6 h and 30 min above 6, page
  - budget-leak: 3 days and 6 h above 1, ticket
- **Windows:** prefix sums make any window one subtraction. Burn = sum(errors) ÷ sum(total), never an average of per-minute ratios.
- **Low traffic:** a rule only counts when both windows hold at least 200 requests.
- **Data:** `gen.py` makes 4 days of traffic with a 20-minute outage, a 0.5% leak and a 3am burst. Volume is random; errors follow the rate exactly, so every run gives the same alerts.
- **Budget (stretch):** budget left over 30 days, and hours until it runs out at the current 6 h burn.

## Results

- 12 unittest tests pass; `check1.py` 7/7, `check2.py` 5/5, `check3.py` 5/5. The full file evaluates in about 0.03 s.
- Outage: pages at 10:00, its first minute. Fast-burn clears at 10:24, 5 minutes after recovery.
- Leak after 3 clean days: never pages, opens a ticket after 14.9 h. Starting on day 2, with 1 day of history: 10.1 h.
- Night burst: no page.
- Full file: the outage alone used 67% of the month's budget, and with the leak the budget ran out on day 3 at 21:56.
- Without the 5-minute window: the outage page stayed on until 10:59.
- With the request guard on the long window only (as the drop specifies): slow-burn paged at 04:52 and 05:57 on day 3 over about 10 failed requests. Requiring 200 requests in both windows fixed it.
- With no guard: the 3am burst paged.
- With a slow-burn threshold of 4 instead of 6: the leak paged.

## In production

Prometheus recording rules for the window ratios, `for:` on alerts to stop flapping (the ticket flapped once on day 2 at 04:49), synthetic probes for low-traffic endpoints, and only real failures counted as errors: a transfer declined for insufficient funds is a correct answer.

## Run it

    python gen.py
    python burn.py
    python -m unittest -v
