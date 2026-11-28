"""The weather at home, so the chick talks about the afternoon the child actually had (rain, heat, cold).

Open-Meteo: free, no key. Only the home's rough location (a city-level latitude and longitude) is sent, never anything
about the child. Refreshed in the background (app.py); `snapshot()` never touches the network, so a turn never waits
for it, and a stale or missing reading is simply left out of the context.
"""

from __future__ import annotations

import time

import httpx

URL = "https://api.open-meteo.com/v1/forecast"
STALE_S = 3 * 3600

# WMO weather codes → (child-level Japanese, English, kind). kind drives code decisions (e.g. no "go and play outside").
_CODES: list[tuple[set[int], str, str, str]] = [
    ({0, 1}, "はれ", "sunny", "fine"),
    ({2}, "はれ ときどき くもり", "partly cloudy", "fine"),
    ({3}, "くもり", "cloudy", "fine"),
    ({45, 48}, "きり", "foggy", "fine"),
    ({51, 53, 55, 56, 57}, "こさめ", "drizzle", "wet"),
    ({61, 63, 65, 66, 67, 80, 81, 82}, "あめ", "rain", "wet"),
    ({71, 73, 75, 77, 85, 86}, "ゆき", "snow", "wet"),
    ({95, 96, 99}, "かみなり", "thunderstorm", "storm"),
]
HOT_C = 31      # feels-like: heatstroke weather (熱中症), stay in and drink water
COLD_C = 3


def describe(code: int | None) -> tuple[str, str, str]:
    for codes, ja, en, kind in _CODES:
        if code in codes:
            return ja, en, kind
    return "", "", "fine"


def parse(data: dict) -> dict | None:
    """Open-Meteo's reply → the few facts the chick needs. None when the reply is unusable."""
    cur = data.get("current") or {}
    if "temperature_2m" not in cur:
        return None
    daily = data.get("daily") or {}
    ja, en, kind = describe(cur.get("weather_code"))
    feels = cur.get("apparent_temperature", cur["temperature_2m"])
    rain_later = (daily.get("precipitation_probability_max") or [None])[0]
    if feels >= HOT_C:
        kind = "hot"
    elif feels <= COLD_C and kind == "fine":
        kind = "cold"
    return {
        "now": ja, "now_en": en, "kind": kind,
        "temp_c": round(cur["temperature_2m"]), "feels_c": round(feels),
        "max_c": round((daily.get("temperature_2m_max") or [cur["temperature_2m"]])[0]),
        "rain_chance_today": rain_later,
    }


class Weather:
    def __init__(self, lat: float, lon: float, tz: str = "Asia/Tokyo", transport=None):
        self.lat, self.lon, self.tz = lat, lon, tz
        self.transport = transport
        self._now: dict | None = None
        self._at = 0.0

    def snapshot(self) -> dict | None:
        """The last reading, or None when there is none or it is older than STALE_S. Never blocks."""
        return dict(self._now) if self._now and time.time() - self._at < STALE_S else None

    async def refresh(self) -> dict | None:
        params = {
            "latitude": self.lat, "longitude": self.lon, "timezone": self.tz, "forecast_days": 1,
            "current": "temperature_2m,apparent_temperature,weather_code,precipitation",
            "daily": "temperature_2m_max,precipitation_probability_max",
        }
        async with httpx.AsyncClient(timeout=8, transport=self.transport) as client:
            resp = await client.get(URL, params=params)
            resp.raise_for_status()
        reading = parse(resp.json())
        if reading:
            self._now, self._at = reading, time.time()
        return reading
