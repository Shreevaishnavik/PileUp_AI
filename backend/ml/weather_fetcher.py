"""
OpenWeatherMap 5-day forecast fetcher with Redis caching.
Uses the FREE 2.5 forecast API (no subscription required).
"""
from __future__ import annotations
import os
import json
from datetime import date, datetime, timedelta
import httpx
import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL = 6 * 3600  # 6 hours


def _get_api_key() -> str:
    """Read key fresh each call so .env updates are picked up without restart."""
    try:
        from dotenv import load_dotenv
        load_dotenv(override=True)
    except ImportError:
        pass
    return os.getenv("OPENWEATHERMAP_KEY", "")


def _get_redis():
    return redis.from_url(REDIS_URL, decode_responses=True)


def get_weather(city: str) -> list[dict]:
    """
    Fetch 5-day weather forecast for city using the FREE 2.5 API.
    Returns list of {date, temp_max, rain_mm} dicts.
    Caches in Redis for 6 hours.
    """
    today_str = date.today().isoformat()
    cache_key = f"weather:{city}:{today_str}"

    try:
        r = _get_redis()
        cached = r.get(cache_key)
        if cached:
            print(f"☁️ Weather for {city}: loaded from cache")
            return json.loads(cached)
    except Exception:
        pass  # Redis unavailable — proceed to API

    api_key = _get_api_key()
    if not api_key:
        print(f"☁️ Weather for {city}: no API key, using mock data")
        return _mock_weather(city)

    try:
        with httpx.Client(timeout=10.0) as client:
            # Use the FREE 5-day/3-hour forecast API
            resp = client.get(
                "https://api.openweathermap.org/data/2.5/forecast",
                params={
                    "q": city,
                    "units": "metric",
                    "appid": api_key,
                },
            )

            if resp.status_code != 200:
                print(f"☁️ Weather API error {resp.status_code}: {resp.text[:200]}")
                return _mock_weather(city)

            wx_data = resp.json()

        # Group 3-hourly data into daily summaries
        daily = {}
        for entry in wx_data.get("list", []):
            dt = datetime.utcfromtimestamp(entry["dt"])
            day_key = dt.date().isoformat()
            if day_key not in daily:
                daily[day_key] = {"temps": [], "rain": 0.0}
            daily[day_key]["temps"].append(entry["main"]["temp_max"])
            # Rain is in mm for 3-hour period
            daily[day_key]["rain"] += entry.get("rain", {}).get("3h", 0.0)

        result = []
        for day_date in sorted(daily.keys())[:7]:
            d = daily[day_date]
            result.append({
                "date": day_date,
                "temp_max": round(max(d["temps"]), 1),
                "rain_mm": round(d["rain"], 2),
            })

        print(f"✅ Weather for {city}: fetched {len(result)} days from OpenWeatherMap")
        for day in result:
            rain_icon = "🌧️" if day["rain_mm"] > 5 else "🌦️" if day["rain_mm"] > 0 else "☀️"
            print(f"   {rain_icon} {day['date']}  {day['temp_max']}°C  rain={day['rain_mm']}mm")

        try:
            r = _get_redis()
            r.setex(cache_key, CACHE_TTL, json.dumps(result))
        except Exception:
            pass

        return result

    except Exception as e:
        print(f"☁️ Weather fetch failed for {city}: {e}")
        return _mock_weather(city)


def _mock_weather(city: str) -> list[dict]:
    """Fallback mock weather when API unavailable."""
    today = date.today()
    return [
        {"date": (today + timedelta(days=i)).isoformat(), "temp_max": 32.0, "rain_mm": 0.0}
        for i in range(7)
    ]

