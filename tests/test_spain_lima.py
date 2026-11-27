"""The Lima owner search (Carlos, 2026-11-27): MAD/BCN -> LIM, depart
5-15 Apr 2027, return 7-14 days later, every stay length priced."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from lib.config import load_route
from lib.sweep import plan_strips
from lib.weekly_status import _stay_buckets

REPO = Path(__file__).resolve().parents[1]


def _lima():
    return load_route(REPO / "routes" / "spain-lima.yaml")


def test_window_and_stays():
    r = _lima()
    assert r.origins == ("MAD", "BCN") and r.destinations == ("LIM",)
    assert not r.is_one_way
    sw = r.search_window
    assert sw.earliest_departure == date(2027, 4, 5)
    assert sw.last_departure(r.stay.min_days) == date(2027, 4, 15)
    assert sw.latest_return == date(2027, 4, 29)   # 15 Apr + 14 days
    assert r.stay.sampled() == tuple(range(7, 15))


def test_calendar_sweep_is_16_strips_covering_the_window():
    strips = plan_strips(_lima(), today=date(2026, 11, 28))
    assert len(strips) == 16                       # 8 stays x 2 origins
    assert {s.origin for s in strips} == {"MAD", "BCN"}
    assert {s.stay_days for s in strips} == set(range(7, 15))


def test_weekly_push_uses_week_buckets():
    assert [b[0] for b in _stay_buckets(_lima())] == ["~1 week", "~2 weeks"]
