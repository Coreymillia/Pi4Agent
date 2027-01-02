"""Low-precision solar position and lunar phase/size helpers for Mote's sky.

No external dependencies. Solar position uses NOAA's fractional-year
approximation; lunar phase uses the synodic month from a known new moon and
the Moon's apparent size uses a low-precision lunar distance series. This is
for art/visuals, not navigation or astronomy-grade ephemerides.
"""

from __future__ import annotations

import math
import time
from datetime import datetime, timezone

_J2000 = datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc)
_REF_NEW_MOON = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
_REF_NEW_MOON_DAYS = (_REF_NEW_MOON - _J2000).total_seconds() / 86400.0
SYNODIC_MONTH_DAYS = 29.530588853


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _coords(config: dict) -> tuple[float, float] | None:
    raw_lat = str(config.get("weather_lat") or "").strip()
    raw_lon = str(config.get("weather_lon") or "").strip()
    if not raw_lat or not raw_lon:
        return None
    try:
        lat = float(raw_lat)
        lon = float(raw_lon)
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None
    return lat, lon


def solar_info(lat: float, lon: float, now: float) -> dict:
    dt = datetime.fromtimestamp(now, tz=timezone.utc)
    day_of_year = dt.timetuple().tm_yday
    hour = dt.hour + dt.minute / 60.0 + dt.second / 3600.0

    gamma = 2.0 * math.pi / 365.0 * (day_of_year - 1 + (hour - 12.0) / 24.0)
    eqtime = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2.0 * gamma)
        - 0.040849 * math.sin(2.0 * gamma)
    )
    decl = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2.0 * gamma)
        + 0.000907 * math.sin(2.0 * gamma)
        - 0.002697 * math.cos(3.0 * gamma)
        + 0.001480 * math.sin(3.0 * gamma)
    )
    # Solar time in minutes, wrapped to the local solar day.
    solar_min = (hour * 60.0 + eqtime + 4.0 * lon) % 1440.0
    hour_angle_deg = solar_min / 4.0 - 180.0  # [-180, 180)
    ha = math.radians(hour_angle_deg)
    latr = math.radians(lat)
    cos_zenith = (
        math.sin(latr) * math.sin(decl)
        + math.cos(latr) * math.cos(decl) * math.cos(ha)
    )
    elevation = math.degrees(math.asin(_clamp(cos_zenith, -1.0, 1.0)))

    cos_h0 = -math.tan(latr) * math.tan(decl)
    if cos_h0 <= -1.0:
        h0 = math.pi
    elif cos_h0 >= 1.0:
        h0 = 0.0
    else:
        h0 = math.acos(cos_h0)
    if h0 > 1e-3:
        progress = _clamp((ha + h0) / (2.0 * h0), 0.0, 1.0)
    else:
        progress = _clamp((hour_angle_deg + 180.0) / 360.0, 0.0, 1.0)

    if elevation > 3.0:
        phase = "day"
    elif elevation > -6.0:
        phase = "dawn" if ha < 0 else "dusk"
    else:
        phase = "night"

    # Screen percentages inside the sky portion of the meadow scene.
    x = 8.0 + progress * 84.0
    y = 46.0 - (_clamp(elevation, -6.0, 70.0) / 70.0) * 39.0
    return {
        "elevation": round(elevation, 2),
        "progress": round(progress, 4),
        "x": round(x, 2),
        "y": round(y, 2),
        "phase": phase,
        "is_up": elevation > -0.833,
        "hour_angle": round(hour_angle_deg, 2),
    }


def _moon_phase_name(phase: float) -> str:
    if phase < 0.02 or phase >= 0.98:
        return "New Moon"
    if phase < 0.23:
        return "Waxing Crescent"
    if phase < 0.27:
        return "First Quarter"
    if phase < 0.48:
        return "Waxing Gibbous"
    if phase < 0.52:
        return "Full Moon"
    if phase < 0.73:
        return "Waning Gibbous"
    if phase < 0.77:
        return "Last Quarter"
    return "Waning Crescent"


def moon_info(now: float, northern: bool = True) -> dict:
    days = (now - _J2000.timestamp()) / 86400.0
    age_days = (days - _REF_NEW_MOON_DAYS) % SYNODIC_MONTH_DAYS
    phase = age_days / SYNODIC_MONTH_DAYS  # 0=new, .25 first quarter, .5=full
    illumination = (1.0 - math.cos(2.0 * math.pi * phase)) / 2.0

    # Low-precision lunar distance (km): ~363k perigee to ~405k apogee.
    m_moon = math.radians((134.963 + 13.064993 * days) % 360.0)
    d_elong = math.radians((297.850 + 12.190749 * days) % 360.0)
    distance = (
        385000.56
        - 20905.355 * math.cos(m_moon)
        - 3699.111 * math.cos(2.0 * d_elong - m_moon)
        - 2955.968 * math.cos(2.0 * d_elong)
        - 569.925 * math.cos(2.0 * m_moon)
    )
    distance = _clamp(distance, 356000.0, 412000.0)
    angular_diameter = math.degrees(
        2.0 * math.atan(1737.4 / distance)
    ) * 60.0
    size_scale = 385000.56 / distance
    return {
        "phase": round(phase, 4),
        "illumination": round(illumination, 3),
        "age_days": round(age_days, 2),
        "name": _moon_phase_name(phase),
        "waxing": phase < 0.5,
        "distance_km": int(round(distance)),
        "angular_diameter_arcmin": round(angular_diameter, 2),
        "size_scale": round(_clamp(size_scale, 0.85, 1.15), 3),
        "north": bool(northern),
    }


def celestial_payload(config: dict, now: float | None = None) -> dict:
    ts = time.time() if now is None else float(now)
    coords = _coords(config)
    has_location = coords is not None
    if coords is None:
        # Approximation aligned with the project's MST display timezone.
        lat, lon = 40.0, -105.0
    else:
        lat, lon = coords
    solar = solar_info(lat, lon, ts)
    moon = moon_info(ts, northern=lat >= 0.0)
    return {
        "now": int(ts),
        "has_location": has_location,
        "lat": round(lat, 4),
        "lon": round(lon, 4),
        "phase": solar["phase"],
        "sun": solar,
        "moon": moon,
    }
