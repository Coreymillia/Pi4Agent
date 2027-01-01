"""Weather and content feeds for Mote (NWS, Wikipedia, quotes)."""

from __future__ import annotations

import copy
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

USER_AGENT = "Pi4Agent/0.3 (https://github.com/Coreymillia/Pi4Agent; local Raspberry Pi Mote)"
NWS_POINTS = "https://api.weather.gov/points/{lat:.4f},{lon:.4f}"
NWS_ALERTS = "https://api.weather.gov/alerts/active?point={lat:.4f},{lon:.4f}"
WIKI_RANDOM_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/random/summary"
WIKI_RANDOM_QUERY = (
    "https://en.wikipedia.org/w/api.php?action=query&generator=random"
    "&grnnamespace=0&grnlimit=1&prop=extracts&exintro=1&explaintext=1"
    "&exsentences=2&format=json&formatversion=2"
)
QUOTE_RANDOM = "https://zenquotes.io/api/random"


def clean_text(raw: object, max_chars: int) -> str:
    text = re.sub(r"\s+", " ", str(raw or "")).strip()
    text = "".join(ch if 32 <= ord(ch) < 127 else " " for ch in text)
    text = re.sub(r"\s+", " ", text).strip()
    if max_chars > 0 and len(text) > max_chars:
        cut = text[:max_chars]
        space = cut.rfind(" ")
        if space > max_chars // 2:
            cut = cut[:space]
        text = cut.rstrip(" .,;:") + "..."
    return text


def fetch_json(url: str, accept: str = "application/json", timeout: int = 12):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": accept},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read()
    return json.loads(body.decode("utf-8", errors="replace"))


def _atomic_write_json(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, indent=2, sort_keys=True))
        fh.flush()
        os.fsync(fh.fileno())
    tmp.replace(path)


def parse_coords(config: dict) -> tuple[float | None, float | None]:
    try:
        lat = float(str(config.get("weather_lat", "")).strip())
        lon = float(str(config.get("weather_lon", "")).strip())
    except (TypeError, ValueError):
        return None, None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None, None
    return lat, lon


class WeatherService:
    """Fetches and caches NWS current/hourly conditions + active alerts."""

    def __init__(self, state_dir: str | Path) -> None:
        self.path = Path(state_dir) / "mote_weather.json"
        self._lock = threading.RLock()
        self._last_attempt = 0.0
        self.data: dict = {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self.data = raw
        except (OSError, json.JSONDecodeError):
            pass

    def _coords_match(self, config: dict, data: dict) -> bool:
        lat, lon = parse_coords(config)
        if lat is None or lon is None:
            return False
        try:
            return (
                abs(float(data.get("lat", 999.0)) - lat) < 1e-4
                and abs(float(data.get("lon", 999.0)) - lon) < 1e-4
            )
        except (TypeError, ValueError):
            return False

    def snapshot(self, config: dict) -> dict | None:
        with self._lock:
            data = copy.deepcopy(self.data) if self.data else {}
        if not data or not self._coords_match(config, data):
            return None
        refresh_seconds = max(1, int(config.get("weather_refresh_minutes", 30))) * 60
        fetched_at = float(data.get("fetched_at") or 0)
        data["enabled"] = bool(config.get("weather_enabled", True))
        data["stale"] = (time.time() - fetched_at) > refresh_seconds * 2
        return data

    def ensure(self, config: dict, force: bool = False) -> bool:
        lat, lon = parse_coords(config)
        if lat is None or lon is None or not config.get("weather_enabled", True):
            return False
        refresh_seconds = max(1, int(config.get("weather_refresh_minutes", 30))) * 60
        now = time.time()
        with self._lock:
            previous = copy.deepcopy(self.data) if self.data else {}
            fresh = (
                self._coords_match(config, previous)
                and previous.get("temperature") is not None
                and (now - float(previous.get("fetched_at") or 0)) < refresh_seconds
            )
            if fresh and not force:
                return True
            if not force and (now - self._last_attempt) < 300:
                return bool(previous) and self._coords_match(config, previous)
            self._last_attempt = now

        data = self._fetch(lat, lon, previous)
        with self._lock:
            self.data = data
            try:
                _atomic_write_json(self.path, data)
            except OSError:
                pass
        return True

    def _fetch(self, lat: float, lon: float, previous: dict) -> dict:
        forecast_url = None
        location_label = ""
        if previous and previous.get("forecast_url"):
            try:
                same = (
                    abs(float(previous.get("lat", 999.0)) - lat) < 1e-4
                    and abs(float(previous.get("lon", 999.0)) - lon) < 1e-4
                )
            except (TypeError, ValueError):
                same = False
            if same:
                forecast_url = str(previous.get("forecast_url"))
                location_label = str(previous.get("location_label") or "")

        if not forecast_url:
            points = fetch_json(
                NWS_POINTS.format(lat=lat, lon=lon), accept="application/geo+json"
            )
            props = points.get("properties", {}) if isinstance(points, dict) else {}
            forecast_url = str(props.get("forecastHourly") or "")
            rel = (props.get("relativeLocation") or {}).get("properties") or {}
            city = clean_text(rel.get("city", ""), 60)
            state = clean_text(rel.get("state", ""), 8)
            location_label = ", ".join(part for part in (city, state) if part)
            if not forecast_url:
                raise ValueError("NWS points response had no forecastHourly URL")

        try:
            hourly = fetch_json(forecast_url, accept="application/geo+json")
        except Exception:
            # Forecast URL may have expired; re-resolve points once.
            points = fetch_json(
                NWS_POINTS.format(lat=lat, lon=lon), accept="application/geo+json"
            )
            props = points.get("properties", {}) if isinstance(points, dict) else {}
            forecast_url = str(props.get("forecastHourly") or "")
            rel = (props.get("relativeLocation") or {}).get("properties") or {}
            city = clean_text(rel.get("city", ""), 60)
            state = clean_text(rel.get("state", ""), 8)
            location_label = ", ".join(part for part in (city, state) if part)
            if not forecast_url:
                raise ValueError("NWS forecast URL missing")
            hourly = fetch_json(forecast_url, accept="application/geo+json")

        periods = hourly.get("properties", {}).get("periods", []) if isinstance(hourly, dict) else []
        if not periods:
            raise ValueError("NWS hourly forecast had no periods")
        current = periods[0]
        temperature = current.get("temperature")
        if temperature is None:
            raise ValueError("NWS forecast had no temperature")
        unit = str(current.get("temperatureUnit") or "F")
        short = clean_text(current.get("shortForecast", ""), 90)
        wind_speed = clean_text(current.get("windSpeed", ""), 30)
        wind_direction = clean_text(current.get("windDirection", ""), 10)

        alerts: list[str] = []
        try:
            alert_doc = fetch_json(
                NWS_ALERTS.format(lat=lat, lon=lon), accept="application/geo+json"
            )
            features = alert_doc.get("features", []) if isinstance(alert_doc, dict) else []
            seen_alerts: set[str] = set()
            for feature in features:
                props = feature.get("properties") or {}
                label = props.get("event") or props.get("headline") or ""
                label = clean_text(label, 120)
                if label and label.lower() not in seen_alerts:
                    seen_alerts.add(label.lower())
                    alerts.append(label)
                if len(alerts) >= 3:
                    break
        except Exception:
            alerts = []

        return {
            "fetched_at": int(time.time()),
            "lat": lat,
            "lon": lon,
            "location_label": location_label,
            "forecast_url": forecast_url,
            "temperature": str(temperature),
            "temperature_unit": unit,
            "short_forecast": short,
            "wind_speed": wind_speed,
            "wind_direction": wind_direction,
            "alerts": alerts,
        }

    # ---- prompt helpers -------------------------------------------------

    def prompt_line(self, config: dict) -> str:
        data = self.snapshot(config)
        if not data:
            return ""
        location = data.get("location_label") or ""
        temp = data.get("temperature")
        unit = data.get("temperature_unit") or "F"
        short = data.get("short_forecast") or ""
        line = f"Weather now"
        if location:
            line += f" in {location}"
        line += f": {temp}°{unit}"
        if short:
            line += f", {short}"
        wind = data.get("wind_speed") or ""
        wind_dir = data.get("wind_direction") or ""
        if wind:
            line += f", wind {wind_dir} {wind}".replace("  ", " ").strip()
        line += "."
        alerts = [a for a in data.get("alerts", []) if a]
        if alerts:
            line += " Active NWS alert: " + "; ".join(alerts[:2]) + "."
        return line

    def content_block(self, config: dict) -> str:
        data = self.snapshot(config)
        if not data:
            return ""
        location = data.get("location_label") or "your area"
        temp = data.get("temperature")
        unit = data.get("temperature_unit") or "F"
        short = data.get("short_forecast") or ""
        wind = data.get("wind_speed") or ""
        parts = [
            f"NWS forecast for {location}: {temp}°{unit}, {short}"
            + (f", wind {wind}" if wind else "")
            + "."
        ]
        alerts = [a for a in data.get("alerts", []) if a]
        if alerts:
            parts.append("Active NWS alerts: " + "; ".join(alerts[:3]) + ".")
        return " ".join(parts)


def fetch_wiki(seen_titles: set[str]) -> dict | None:
    def parse_summary(doc: dict) -> dict | None:
        if not isinstance(doc, dict):
            return None
        title = clean_text(doc.get("title", ""), 120)
        extract = clean_text(doc.get("extract") or "", 480)
        if not title or not extract:
            return None
        if title.lower() in seen_titles:
            return None
        return {
            "source": "wiki",
            "item_id": title.lower(),
            "title": title,
            "description": clean_text(doc.get("description", ""), 140),
            "extract": extract,
        }

    for _ in range(3):
        try:
            doc = fetch_json(WIKI_RANDOM_SUMMARY)
            item = parse_summary(doc)
            if item:
                return item
        except Exception:
            pass
        try:
            doc = fetch_json(WIKI_RANDOM_QUERY)
            pages = (doc.get("query") or {}).get("pages") if isinstance(doc, dict) else None
            if pages:
                item = parse_summary(pages[0])
                if item:
                    return item
        except Exception:
            continue
    return None


def fetch_quote(seen_quotes: set[str]) -> dict | None:
    for _ in range(3):
        try:
            doc = fetch_json(QUOTE_RANDOM)
        except Exception:
            return None
        items = doc if isinstance(doc, list) else []
        if not items:
            continue
        item = items[0] if isinstance(items[0], dict) else {}
        quote = clean_text(item.get("q", ""), 300)
        author = clean_text(item.get("a", ""), 80)
        if not quote:
            continue
        key = quote.lower()[:80]
        if key in seen_quotes:
            continue
        return {
            "source": "quotes",
            "item_id": key,
            "quote": quote,
            "author": author or "Unknown",
        }
    return None


def wiki_prompt_block(item: dict) -> str:
    parts = [f"A random Wikipedia article has surfaced. Title: {item['title']}."]
    if item.get("description"):
        parts.append(f"Description: {item['description']}.")
    parts.append(f"Extract: {item['extract']}")
    return " ".join(parts)


def quote_prompt_block(item: dict) -> str:
    return (
        f"A random quotation has surfaced. Quote: \"{item['quote']}\" "
        f"Author: {item['author']}."
    )
