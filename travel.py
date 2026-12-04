"""Geocoding and travel-time lookup.

Free, no API key:
  * Geocoding: OpenStreetMap Nominatim (max 1 request/second, needs a User-Agent).
  * Travel times: OSRM "table" service (one request returns every pair).
    Public servers by routing.openstreetmap.de have separate car / bike / foot
    profiles.
If the routing service is unreachable we fall back to a straight-line estimate
(haversine distance x detour factor / average speed) and tell the caller so.

Public transit is NOT covered: there is no free global transit routing API.
"""
from __future__ import annotations

import math
import os
import threading
import time
from functools import lru_cache

import requests

USER_AGENT = os.environ.get("TRAVEL_USER_AGENT", "daytrip-planner-class-project/1.0")
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_BASE = {
    "car": "https://routing.openstreetmap.de/routed-car",
    "bike": "https://routing.openstreetmap.de/routed-bike",
    "foot": "https://routing.openstreetmap.de/routed-foot",
}
# (average km/h, detour factor over straight line) for the fallback estimate
FALLBACK = {"car": (30, 1.4), "bike": (14, 1.3), "foot": (4.8, 1.25)}
TIMEOUT = 15


class GeocodeError(Exception):
    pass


_rate_lock = threading.Lock()
_last_call = [0.0]


def _throttle():
    with _rate_lock:
        wait = 1.05 - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()


@lru_cache(maxsize=512)
def geocode(query: str) -> tuple[float, float, str]:
    """Return (lat, lon, display_name) or raise GeocodeError."""
    query = query.strip()
    if not query:
        raise GeocodeError("Empty location.")
    _throttle()
    try:
        r = requests.get(
            NOMINATIM_URL,
            params={"q": query, "format": "jsonv2", "limit": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise GeocodeError(f"Couldn't reach the location search service ({exc.__class__.__name__}).") from exc
    if not data:
        raise GeocodeError(f"Couldn't find “{query}”. Try adding the city or a fuller address.")
    hit = data[0]
    return float(hit["lat"]), float(hit["lon"]), hit.get("display_name", query)


def haversine_km(a, b) -> float:
    (lat1, lon1), (lat2, lon2) = a, b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def estimate_matrix(coords, mode="car") -> list[list[int]]:
    speed, detour = FALLBACK[mode]
    return [
        [0 if i == j else math.ceil(haversine_km(a, b) * detour / speed * 60)
         for j, b in enumerate(coords)]
        for i, a in enumerate(coords)
    ]


def routed_matrix(coords, mode="car") -> list[list[int]]:
    """Whole-minute travel times between all pairs via OSRM. Raises on failure."""
    # OSRM wants lon,lat. These servers expose every profile under "driving".
    pts = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in coords)
    url = f"{OSRM_BASE[mode]}/table/v1/driving/{pts}"
    r = requests.get(url, params={"annotations": "duration"}, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    r.raise_for_status()
    body = r.json()
    if body.get("code") != "Ok":
        raise RuntimeError(body.get("message") or body.get("code"))
    out = []
    for i, row in enumerate(body["durations"]):
        if any(v is None for k, v in enumerate(row) if k != i):
            raise RuntimeError("No route between some locations (different landmasses?).")
        out.append([0 if i == j else math.ceil(v / 60) for j, v in enumerate(row)])
    return out


def travel_matrix(coords, mode="car"):
    """Return (matrix_in_minutes, source, warning_or_None)."""
    if mode not in OSRM_BASE:
        raise ValueError(f"Unknown travel mode: {mode}")
    try:
        return routed_matrix(coords, mode), "routing", None
    except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
        return (
            estimate_matrix(coords, mode),
            "estimate",
            "Live routing was unavailable, so travel times are straight-line estimates "
            f"({exc.__class__.__name__}). Treat them as rough.",
        )
