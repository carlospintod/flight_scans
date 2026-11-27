# Owner search switch: Nairobi paused, Lima active (2026-11-27)

Carlos's call: pause the NBO search completely; track MAD/BCN → LIM,
departures 5–15 Apr 2027, return 7–14 days later.

## What changed

- `routes/spain-lima.yaml`: fixed window (earliest 2027-04-05, latest
  departure 2027-04-15, latest return 2027-04-29), stays 7–14 priced
  every day (`step_days: 1`). Calendar sweep = 8 stays × 2 origins = 16
  strips/week (NBO was 20), so the serpapi pool burns slightly less.
- No `skip_if_min_above` and no `followup` price bands: there is no Lima
  price history to set them from, so follow-ups use the default
  lowest-price / baseline-drop rule. Add bands once a few weeks of
  calendar data exist.
- Live Turso, applied 2026-11-27 with
  `scripts/apply_route.py --route spain-lima --activate-owner --pause-search spain-nairobi`:
  spain-lima = active/owner, spain-nairobi = paused. Its rows and
  history stay in the DB; un-pausing is `UPDATE searches SET status='active'`.
- `apply_route.py` gained `--activate-owner` and `--pause-search` (also
  as apply-route workflow inputs). A pause that would leave zero active
  searches is refused: run_batch treats that as fatal.
- `bootstrap_owner` default, scan.yml legacy default, run_scan default,
  web /ops + radar + route-config API now point at spain-lima.
- Weekly push: city label follows the destination; "cheapest by stay"
  buckets follow the route's stay range (~1 week / ~2 weeks for Lima).
  Watchdog push titles say "Tracker" (check ids `nbo_*` kept so their
  state rows carry over).

## Gotcha found

`apply_route.py` did not load `.env`, so a local run wrote the local
SQLite file instead of Turso. Fixed (loads `.env` like run_batch).
