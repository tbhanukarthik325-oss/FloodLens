from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from threading import Lock
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ml.flood_prediction.model import ZONES


API_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_SECONDS = 600
LOCAL_TZ = timezone(timedelta(hours=5, minutes=30), name="IST")
_cache_lock = Lock()
_cached_at = 0.0
_cached_weather: dict | None = None


def season_context(now: datetime | None = None) -> dict[str, str]:
    month = (now or datetime.now(LOCAL_TZ)).month
    if month in (12, 1, 2):
        key, label = "winter", "Winter"
        detail = "Track overnight lows, dry spells and changing gusts across all districts."
    elif month in (3, 4, 5):
        key, label = "hot", "Hot season"
        detail = "Track feels-like heat and hot, dry wind conditions district by district."
    elif month in (6, 7, 8, 9):
        key, label = "monsoon", "Monsoon"
        detail = "Track local rain accumulation, runoff pressure and changing wind gusts."
    else:
        key, label = "post-monsoon", "Post-monsoon"
        detail = "Track late-season rain, wind shifts and overnight temperature changes."
    return {"key": key, "label": label, "detail": detail}


def _number(value: object, decimals: int = 1) -> float | None:
    try:
        return round(float(value), decimals) if value is not None else None
    except (TypeError, ValueError):
        return None


def _mean(values: list[float | None]) -> float | None:
    numbers = [value for value in values if value is not None]
    return round(sum(numbers) / len(numbers), 1) if numbers else None


def _hot_wind_score(apparent: float | None, wind: float | None, humidity: float | None) -> int:
    if apparent is None or wind is None or humidity is None:
        return 0
    # A simple screening indicator for concurrent heat, dry air and wind.
    score = max(0, apparent - 32) * 5 + max(0, wind - 10) + max(0, 45 - humidity) * 0.5
    return min(100, round(score))


def _offline_weather(message: str = "Live weather is temporarily unavailable.") -> dict:
    return {
        "available": False,
        "source": "Offline",
        "observed_at": None,
        "temperature_c": None,
        "apparent_temperature_c": None,
        "precipitation_mm": None,
        "humidity_pct": None,
        "wind_kmh": None,
        "wind_gust_kmh": None,
        "hot_wind_score": None,
        "next_6h_mm": None,
        "hours": [],
        "districts": [],
        "season": season_context(),
        "message": message,
    }


def _district_weather(location: dict, zone: dict) -> dict:
    current = location.get("current", {})
    hourly = location.get("hourly", {})
    times = hourly.get("time", [])[:24]
    fields = {
        "precipitation": hourly.get("precipitation", []),
        "probability": hourly.get("precipitation_probability", []),
        "temperature": hourly.get("temperature_2m", []),
        "apparent": hourly.get("apparent_temperature", []),
        "wind": hourly.get("wind_speed_10m", []),
        "gust": hourly.get("wind_gusts_10m", []),
        "direction": hourly.get("wind_direction_10m", []),
        "humidity": hourly.get("relative_humidity_2m", []),
    }
    hours = []
    for index, time_label in enumerate(times):
        get = lambda name: fields[name][index] if index < len(fields[name]) else None
        amount = _number(get("precipitation")) or 0.0
        probability = _number(get("probability"), 0) or 0
        temperature = _number(get("temperature"))
        apparent = _number(get("apparent"))
        wind = _number(get("wind"))
        gust = _number(get("gust"))
        humidity = _number(get("humidity"), 0)
        hours.append(
            {
                "time": time_label,
                "precipitation_mm": amount,
                "probability_pct": int(probability),
                "temperature_c": temperature,
                "apparent_temperature_c": apparent,
                "wind_kmh": wind,
                "wind_gust_kmh": gust,
                "wind_direction_deg": _number(get("direction"), 0),
                "humidity_pct": humidity,
                "hot_wind_score": _hot_wind_score(apparent, wind, humidity),
            }
        )

    next_6h_mm = round(sum(item["precipitation_mm"] for item in hours[:6]), 1)
    temperature = _number(current.get("temperature_2m"))
    apparent = _number(current.get("apparent_temperature"))
    wind = _number(current.get("wind_speed_10m"))
    gust = _number(current.get("wind_gusts_10m"))
    humidity = _number(current.get("relative_humidity_2m"), 0)
    precipitation = _number(current.get("precipitation")) or 0.0
    current_hot_wind = _hot_wind_score(apparent, wind, humidity)
    return {
        "zone_id": zone["id"],
        "observed_at": current.get("time"),
        "temperature_c": temperature,
        "apparent_temperature_c": apparent,
        "precipitation_mm": precipitation,
        "humidity_pct": humidity,
        "wind_kmh": wind,
        "wind_gust_kmh": gust,
        "wind_direction_deg": _number(current.get("wind_direction_10m"), 0),
        "hot_wind_score": current_hot_wind,
        "rainfall_intensity_mm_h": max(precipitation, next_6h_mm / 6),
        "next_6h_mm": next_6h_mm,
        "min_temperature_24h_c": min(
            (item["temperature_c"] for item in hours if item["temperature_c"] is not None),
            default=temperature,
        ),
        "hours": hours,
    }


def _aggregate_hours(districts: list[dict]) -> list[dict]:
    if not districts:
        return []
    common_hours = min((len(item["hours"]) for item in districts), default=0)
    aggregate = []
    for index in range(common_hours):
        items = [item["hours"][index] for item in districts]
        aggregate.append(
            {
                "time": items[0]["time"],
                "precipitation_mm": max(item["precipitation_mm"] for item in items),
                "probability_pct": max(item["probability_pct"] for item in items),
                "temperature_c": _mean([item["temperature_c"] for item in items]),
                "apparent_temperature_c": max(
                    (item["apparent_temperature_c"] for item in items if item["apparent_temperature_c"] is not None),
                    default=None,
                ),
                "wind_kmh": max(
                    (item["wind_kmh"] for item in items if item["wind_kmh"] is not None), default=None
                ),
                "wind_gust_kmh": max(
                    (item["wind_gust_kmh"] for item in items if item["wind_gust_kmh"] is not None),
                    default=None,
                ),
                "humidity_pct": _mean([item["humidity_pct"] for item in items]),
                "cold_min_c": min(
                    (item["temperature_c"] for item in items if item["temperature_c"] is not None),
                    default=None,
                ),
                "hot_wind_score": max(item["hot_wind_score"] for item in items),
            }
        )
    return aggregate


def get_weather() -> dict:
    global _cached_at, _cached_weather
    now = time.monotonic()
    with _cache_lock:
        if _cached_weather and now - _cached_at < CACHE_SECONDS:
            return dict(_cached_weather)

    query = urlencode(
        {
            "latitude": ",".join(str(zone["latitude"]) for zone in ZONES),
            "longitude": ",".join(str(zone["longitude"]) for zone in ZONES),
            "current": "temperature_2m,apparent_temperature,precipitation,relative_humidity_2m,wind_speed_10m,wind_direction_10m,wind_gusts_10m",
            "hourly": "temperature_2m,apparent_temperature,precipitation,precipitation_probability,relative_humidity_2m,wind_speed_10m,wind_direction_10m,wind_gusts_10m",
            "forecast_hours": 24,
            "timezone": "Asia/Kolkata",
        }
    )
    request = Request(
        f"{API_URL}?{query}",
        headers={"User-Agent": "FloodLens/2.0 (Telangana district weather prototype)"},
    )
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
        locations = payload if isinstance(payload, list) else [payload]
        districts = [
            _district_weather(location, zone)
            for location, zone in zip(locations, ZONES)
            if isinstance(location, dict)
        ]
        if len(districts) != len(ZONES):
            raise ValueError("Weather service returned an incomplete district list")

        hours = _aggregate_hours(districts)
        current_temperatures = [item["temperature_c"] for item in districts]
        current_apparent = [item["apparent_temperature_c"] for item in districts]
        humidity = [item["humidity_pct"] for item in districts]
        wind = [item["wind_kmh"] for item in districts]
        gust = [item["wind_gust_kmh"] for item in districts]
        weather = {
            "available": True,
            "source": "Open-Meteo",
            "observed_at": districts[0]["observed_at"] if districts else None,
            "temperature_c": _mean(current_temperatures),
            "apparent_temperature_c": max((value for value in current_apparent if value is not None), default=None),
            "precipitation_mm": max((item["precipitation_mm"] for item in districts), default=0.0),
            "humidity_pct": _mean(humidity),
            "wind_kmh": max((value for value in wind if value is not None), default=None),
            "wind_gust_kmh": max((value for value in gust if value is not None), default=None),
            "hot_wind_score": max((item["hot_wind_score"] for item in districts), default=0),
            "next_6h_mm": max((item["next_6h_mm"] for item in districts), default=0.0),
            "hours": hours,
            "districts": districts,
            "season": season_context(),
            "message": None,
        }
    except Exception as error:
        weather = _offline_weather(f"Live weather is temporarily unavailable: {type(error).__name__}.")

    with _cache_lock:
        _cached_at = time.monotonic()
        _cached_weather = weather
    return dict(weather)
