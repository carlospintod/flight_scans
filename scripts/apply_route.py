#!/usr/bin/env python
"""Push a route's YAML into the live DB, and optionally pause one-way
searches to a destination — the no-login path for owner edits.

The DB row normally wins over the YAML seed (lib/route_store). This
script is the deliberate exception: the committed YAML becomes the
effective config. Run from the `apply-route` workflow (Turso secrets),
or locally against SQLite.

Usage: python scripts/apply_route.py --route spain-lima
           [--activate-owner] [--pause-search spain-nairobi]
           [--pause-one-way-to NBO] [--dry-run]

Switching the owner search (2026-11-27, NBO -> Lima):
    --route spain-lima --activate-owner --pause-search spain-nairobi
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
# Same as run_batch: a local run reaches Turso when .env has its keys
# (without this it silently wrote the local SQLite file, 2026-11-27).
load_dotenv(dotenv_path=REPO / ".env")

from lib import db as db_mod  # noqa: E402
from lib.config import ConfigError, load_route, route_from_json  # noqa: E402
from lib.route_store import get_route_config_json, save_route_config  # noqa: E402


def _summary(route) -> str:
    sw = route.search_window
    return (f"{route.trip_type} {','.join(route.origins)}->"
            f"{','.join(route.destinations)} "
            f"{sw.earliest_departure}..{sw.latest_return} "
            f"stay {route.stay.min_days}-{route.stay.max_days}d")


def _activate_owner(conn, route_id: str, *, dry_run: bool) -> None:
    """Make `route_id` an active owner search (create the row if needed).
    Owner priority is what gives a search the calendar sweep."""
    row = conn.execute("SELECT status, priority FROM searches "
                       "WHERE search_id = ?", (route_id,)).fetchone()
    was = f"{row[0]}/{row[1]}" if row else "no row"
    print(f"activate {route_id} as owner search (was: {was})")
    if dry_run:
        return
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if row is None:
        conn.execute(
            "INSERT INTO searches (search_id, user_id, status, is_public, "
            "notify, priority, created_at, updated_at) "
            "VALUES (?, 1, 'active', 1, 'every_run', 'owner', ?, ?)",
            (route_id, now, now))
    else:
        conn.execute(
            "UPDATE searches SET status = 'active', priority = 'owner', "
            "updated_at = ? WHERE search_id = ?", (now, route_id))


def _pause_searches(conn, ids: list[str], *, dry_run: bool) -> list[str]:
    """Pause the given active searches. Refuses (writes nothing) when that
    would leave no active search: run_batch treats zero active searches as
    fatal, so a pause must always come with a replacement."""
    targets = [sid for sid in ids if conn.execute(
        "SELECT 1 FROM searches WHERE search_id = ? AND status = 'active'",
        (sid,)).fetchone()]
    for sid in ids:
        if sid not in targets:
            print(f"pause {sid}: not an active search, nothing to do")
    if not targets:
        return []
    marks = ",".join("?" * len(targets))
    left = conn.execute(
        f"SELECT COUNT(*) FROM searches WHERE status = 'active' "
        f"AND search_id NOT IN ({marks})", targets).fetchone()[0]
    if left == 0 and not dry_run:
        raise SystemExit("refusing to pause: no active search would be "
                         "left (activate a replacement first)")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for sid in targets:
        print(f"pause {sid}")
        if not dry_run:
            conn.execute(
                "UPDATE searches SET status = 'paused', updated_at = ? "
                "WHERE search_id = ? AND status = 'active'", (now, sid))
    return targets


def apply(conn, route_id: str, routes_dir: Path, *,
          pause_one_way_to: str | None, dry_run: bool,
          activate_owner: bool = False,
          pause_search: list[str] | None = None) -> list[str]:
    """Returns the search_ids that were (or would be) paused."""
    new = load_route(routes_dir / f"{route_id}.yaml")
    raw = get_route_config_json(conn, route_id)
    if raw is None:
        print(f"{route_id}: no DB row yet")
    else:
        try:
            print(f"{route_id} DB  : {_summary(route_from_json(raw))}")
        except ConfigError as exc:
            print(f"{route_id} DB  : unparseable ({exc})")
    print(f"{route_id} YAML: {_summary(new)}")
    if not dry_run:
        save_route_config(conn, new)
        print(f"{route_id}: YAML applied to DB")
    if activate_owner:
        _activate_owner(conn, route_id, dry_run=dry_run)

    paused: list[str] = []
    if pause_search:
        paused += _pause_searches(conn, pause_search, dry_run=dry_run)
    if pause_one_way_to:
        dest = pause_one_way_to.upper()
        rows = conn.execute(
            "SELECT s.search_id, r.config_json FROM searches s "
            "JOIN routes r ON r.route_id = s.search_id "
            "WHERE s.status = 'active'").fetchall()
        for row in rows:
            try:
                r = route_from_json(row[1])
            except ConfigError:
                continue
            if r.is_one_way and dest in r.destinations and row[0] not in paused:
                paused.append(row[0])
                print(f"pause {row[0]}: {_summary(r)}")
        if not paused:
            print(f"no active one-way searches to {dest}")
        if paused and not dry_run:
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for sid in paused:
                conn.execute(
                    "UPDATE searches SET status = 'paused', updated_at = ? "
                    "WHERE search_id = ? AND status = 'active'", (now, sid))
            print(f"paused {len(paused)} search(es)")
    if dry_run:
        print("dry run: nothing written")
    return paused


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", required=True)
    ap.add_argument("--pause-one-way-to", default=None)
    ap.add_argument("--activate-owner", action="store_true",
                    help="make this route the active owner search")
    ap.add_argument("--pause-search", action="append", default=[],
                    help="pause this search id (repeatable)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    with db_mod.connect(REPO / "data" / "tracker.db") as conn:
        db_mod.ensure_schema(conn)
        apply(conn, args.route, REPO / "routes",
              pause_one_way_to=args.pause_one_way_to, dry_run=args.dry_run,
              activate_owner=args.activate_owner,
              pause_search=args.pause_search)
        conn.commit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
