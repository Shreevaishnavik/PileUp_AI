"""
Festival calendar loader from local JSON data files.
"""
from __future__ import annotations
import json
import os
from datetime import date, timedelta
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "/app/data"))
_COUNTRY_ALIASES = {
    "india": "india",
    "in": "india",
    "nigeria": "nigeria",
    "ng": "nigeria",
    "kenya": "kenya",
    "ke": "kenya",
    "sea": "sea",
    "malaysia": "sea",
    "indonesia": "sea",
    "singapore": "sea",
    "thailand": "sea",
    "philippines": "sea",
}


def get_festivals(
    city: str,
    country: str,
    week_start: date,
    week_end: date,
) -> list[dict]:
    """
    Load festivals from /data/festivals/{country}.json.
    Filter events within [week_start - 3 days, week_end + 3 days].
    Returns list of {name, date, impact_score, demand_skus}.
    """
    country_key = _COUNTRY_ALIASES.get(country.lower(), "india")
    festival_file = DATA_DIR / "festivals" / f"{country_key}.json"

    # Fallback to local dev path
    if not festival_file.exists():
        local_path = Path(__file__).parent.parent.parent / "data" / "festivals" / f"{country_key}.json"
        if local_path.exists():
            festival_file = local_path
        else:
            return []

    try:
        with open(festival_file, "r", encoding="utf-8") as f:
            all_festivals: list[dict] = json.load(f)
    except Exception:
        return []

    window_start = week_start - timedelta(days=3)
    window_end = week_end + timedelta(days=3)

    matching = []
    for festival in all_festivals:
        try:
            f_date = date.fromisoformat(festival["date"])
            if window_start <= f_date <= window_end:
                matching.append({
                    "name": festival["name"],
                    "date": festival["date"],
                    "impact_score": festival.get("impact_score", 1),
                    "demand_skus": festival.get("demand_skus", []),
                    "region": festival.get("region", "all"),
                })
        except (KeyError, ValueError):
            continue

    return sorted(matching, key=lambda f: f["date"])
