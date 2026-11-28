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

## Budget after the switch (SerpApi `serpapi` pool, 250/month, 25 margin → 225 usable)

Replaces the Nairobi table in `passive-vuelazo-reliable-nbo-2026-11-14.md`.

| Use | Calls/month | Notes |
|---|---|---|
| regular Lima scans (Mon/Wed/Sat, ~13/month) | 65–91 | 5 used per scan (measured, run 81384030df44), 7 reserved at most |
| calendar sweep, 16 strips weekly | ~69 | 8 stays × 2 origins × 31/7; an 11-day departure range is one call per strip |
| **total** | **~134–160 of 225** | ~65–91 spare (Nairobi left ~47–60) |
| `serpapi_vz` Explore collector | 186 of 225 | unchanged |
| `searchapi` lifetime | 0 | 12 usable, untouched |

Until the 6 Dec renewal: 34 usable after the first Lima run. The sweep
only spends what is left after 6 scans × 7 of headroom + this scan's 7
(49), so it stays at 0 until renewal, as Carlos chose on 2026-11-14
("let the sweep shrink"). The 4 scheduled scans left (28 Nov, 30 Nov,
2 Dec, 5 Dec) need ~20, leaving ~14. The **first Lima calendar sweep is
the first scan after renewal, Mon 7 Dec**. Until then Lima is priced by
the 5-call grid per scan, so window coverage stays low (5 of 176 date
pairs after run 1).

## First run (2026-11-27, Actions run 46025190466, batch 81384030df44)

- 1 active search (spain-lima), ok, 17 rows, 0 alerts, ~2 min.
- Receipt: `serpapi reserved 5 used 5` · `aviasales reserved 2 used 2`
  (free) · no googleflights reservation · no SearchAPI spend.
- Calendar sweep skipped: "no spare serpapi budget this run (39
  available, keeping 6 scans of headroom)".
- No scraper verification: candidates are picked at plan time, and
  Lima had no fares yet. The next scan nominates from this run's rows.
- Cheapest in the window: 623 € MAD, 6→17, 10→24 and 14→23 Apr
  (SerpApi). Aviasales returned 585 € MAD 12→27 Feb, which is outside the
  window and ignored.
- Confidence: low, capped by coverage (5 of 176 date pairs, 3%).

## Gotcha found

`apply_route.py` did not load `.env`, so a local run wrote the local
SQLite file instead of Turso. Fixed (loads `.env` like run_batch).
