"""
OpenWeatherMap 7-day forecast fetcher with Redis caching.
"""
from __future__ import annotations
import os
import json
from datetime import date
import httpx
import redis

OPENWEATHERMAP_KEY = os.getenv("OPENWEATHERMAP_KEY", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL = 6 * 3600  # 6 hours


def _get_redis():
    return redis.from_url(REDIS_URL, decode_responses=True)


def get_weather(city: str) -> list[dict]:
    """
    Fetch 7-day weather forecast for city.
    Returns list of {date, temp_max, rain_mm} dicts.
    Caches in Redis for 6 hours.
    """
    today_str = date.today().isoformat()
    cache_key = f"weather:{city}:{today_str}"

    try:
        r = _get_redis()
        cached = r.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass  # Redis unavailable — proceed to API

    if not OPENWEATHERMAP_KEY:
        return _mock_weather(city)

    try:
        with httpx.Client(timeout=10.0) as client:
            # First get geocoding
            geo_resp = client.get(
                "http://api.openweathermap.org/geo/1.0/direct",
                params={"q": city, "limit": 1, "appid": OPENWEATHERMAP_KEY},
            )
            geo_data = geo_resp.json()
            if not geo_data:
                return _mock_weather(city)

            lat = geo_data[0]["lat"]
            lon = geo_data[0]["lon"]

            # 7-day daily forecast
            wx_resp = client.get(
                "https://api.openweathermap.org/data/3.0/onecall",
                params={
                    "lat": lat, "lon": lon,
                    "exclude": "current,minutely,hourly,alerts",
                    "units": "metric",
                    "appid": OPENWEATHERMAP_KEY,
                },
            )
            wx_data = wx_resp.json()

        result = []
        for day in wx_data.get("daily", [])[:7]:
            from datetime import datetime
            day_date = datetime.utcfromtimestamp(day["dt"]).date().isoformat()
            result.append({
                "date": day_date,
                "temp_max": round(day["temp"]["max"], 1),
                "rain_mm": round(day.get("rain", 0.0), 2),
            })

        try:
            r = _get_redis()
            r.setex(cache_key, CACHE_TTL, json.dumps(result))
        except Exception:
            pass

        return result

    except Exception:
        return _mock_weather(city)


def _mock_weather(city: str) -> list[dict]:
    """Fallback mock weather when API unavailable."""
    from datetime import timedelta
    today = date.today()
    return [
        {"date": (today + timedelta(days=i)).isoformat(), "temp_max": 32.0, "rain_mm": 0.0}
        for i in range(7)
    ]
