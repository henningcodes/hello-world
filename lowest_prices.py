#!/usr/bin/env python3
"""Fetch German day-ahead prices from energy-charts.info since 2022 and
print the five most-negative hours.

The API recently switched to 15-minute resolution; quarter-hour values
are averaged back to hourly buckets before ranking.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from datetime import datetime, timezone

import requests

API = "https://api.energy-charts.info/price"
BZN = "DE-LU"
START_YEAR = 2022


HEADERS = {"User-Agent": "lowest-prices-script/1.0 (research)"}


def fetch_year(year: int) -> dict:
    params = {
        "bzn": BZN,
        "start": f"{year}-01-01T00:00+01:00",
        "end": f"{year + 1}-01-01T00:00+01:00",
    }
    r = requests.get(API, params=params, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return r.json()


def to_hourly(unix_seconds: list[int], prices: list[float]) -> dict[int, float]:
    """Average all sub-hourly samples that fall inside the same wall-clock hour."""
    buckets: dict[int, list[float]] = defaultdict(list)
    for ts, px in zip(unix_seconds, prices):
        if px is None:
            continue
        hour_start = ts - (ts % 3600)
        buckets[hour_start].append(px)
    return {h: sum(v) / len(v) for h, v in buckets.items()}


def main() -> int:
    today_year = datetime.now(timezone.utc).year
    hourly: dict[int, float] = {}

    for year in range(START_YEAR, today_year + 1):
        print(f"fetching {year}...", file=sys.stderr)
        data = fetch_year(year)
        ts = data.get("unix_seconds") or []
        px = data.get("price") or []
        if not ts:
            print(f"  no data for {year}", file=sys.stderr)
            continue
        step = ts[1] - ts[0] if len(ts) > 1 else 3600
        print(
            f"  {len(ts):>6} samples, step={step}s "
            f"({'hourly' if step == 3600 else 'quarter-hourly' if step == 900 else 'other'})",
            file=sys.stderr,
        )
        hourly.update(to_hourly(ts, px))

    if not hourly:
        print("no data fetched", file=sys.stderr)
        return 1

    print(f"\ntotal hourly buckets: {len(hourly):,}\n")

    five_lowest = sorted(hourly.items(), key=lambda kv: kv[1])[:5]
    print("Five most-negative hours for Germany (DE-LU) since 2022:")
    print(f"{'rank':>4}  {'timestamp (UTC)':<20}  {'price EUR/MWh':>14}")
    for i, (h, p) in enumerate(five_lowest, 1):
        when = datetime.fromtimestamp(h, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
        print(f"{i:>4}  {when:<20}  {p:>14.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
