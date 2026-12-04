"""Daytrip Planner: Flask server. Run with `python app.py`, open http://localhost:5000."""
from __future__ import annotations

import os

from flask import Flask, jsonify, request

import planner
import travel

app = Flask(__name__, static_folder="static", static_url_path="/static")


@app.get("/")
def index():
    return app.send_static_file("index.html")


def _minutes(value, label, errors, required=True):
    """'HH:MM' -> minutes since midnight."""
    if value in (None, ""):
        if required:
            errors.append(f"{label}: time is missing.")
        return None
    try:
        h, m = str(value).split(":")
        h, m = int(h), int(m)
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError
        return h * 60 + m
    except ValueError:
        errors.append(f"{label}: “{value}” isn't a valid time.")
        return None


def _int(value, label, errors, lo=0, hi=1440):
    try:
        v = int(value)
        if not lo <= v <= hi:
            raise ValueError
        return v
    except (TypeError, ValueError):
        errors.append(f"{label}: enter a whole number between {lo} and {hi}.")
        return None


def _locate(label, candidates, errors, places):
    """Geocode the first candidate query that resolves."""
    last = None
    for q in candidates:
        try:
            lat, lon, shown = travel.geocode(q)
            places.append({"label": label, "lat": lat, "lon": lon, "found_as": shown})
            return (lat, lon)
        except travel.GeocodeError as exc:
            last = exc
    errors.append(f"{label}: {last}")
    return None


@app.post("/api/plan")
def plan_trip():
    body = request.get_json(silent=True) or {}
    errors: list[str] = []
    city = (body.get("city") or "").strip()
    mode = body.get("mode", "car")
    if mode not in travel.OSRM_BASE:
        errors.append("Choose driving, biking, or walking.")

    day = body.get("day") or {}
    day_start = _minutes(day.get("start_time"), "Day start", errors)
    day_end = _minutes(day.get("end_time"), "Day end", errors)
    start_loc = (day.get("start_location") or "").strip()
    end_loc = (day.get("end_location") or "").strip() or start_loc
    if not start_loc:
        errors.append("Enter a starting location.")

    stops = []
    stop_queries = []
    for i, s in enumerate(body.get("stops") or [], start=1):
        name = (s.get("name") or "").strip()
        label = name or f"Destination {i}"
        if not name:
            errors.append(f"Destination {i}: add a name.")
            continue
        opens = _minutes(s.get("opens"), f"{label} opening time", errors)
        closes = _minutes(s.get("closes"), f"{label} closing time", errors)
        visit = _int(s.get("visit"), f"{label} visit length (min)", errors, 5, 720)
        res = None
        if s.get("reservation"):
            res = _minutes(s.get("reservation"), f"{label} reservation", errors)
        if None in (opens, closes, visit):
            continue
        stops.append(planner.Stop(name, opens, closes, visit, res))
        addr = (s.get("address") or "").strip()
        stop_queries.append(
            [f"{addr}, {city}".strip(", ")] * bool(addr) + [f"{name}, {city}".strip(", "), name]
        )

    breaks = []
    for i, b in enumerate(body.get("breaks") or [], start=1):
        name = (b.get("name") or "").strip() or f"Break {i}"
        earliest = _minutes(b.get("earliest"), f"{name} earliest start", errors)
        latest = _minutes(b.get("latest_end"), f"{name} latest end", errors)
        dur = _int(b.get("duration"), f"{name} length (min)", errors, 5, 240)
        if None in (earliest, latest, dur):
            continue
        breaks.append(planner.Break(name, earliest, latest, dur))

    if len(stops) > planner.MAX_STOPS:
        errors.append(f"Too many destinations: the limit is {planner.MAX_STOPS} per day.")
    if not stops and not errors:
        errors.append("Add at least one destination.")
    if len(breaks) > planner.MAX_BREAKS:
        errors.append(f"Too many breaks: the limit is {planner.MAX_BREAKS}.")
    if errors:
        return jsonify(ok=False, errors=errors), 400

    # Cheap feasibility checks before spending time on network calls.
    pre = planner._validate(stops, breaks, [[0] * (len(stops) + 2)] * (len(stops) + 2), day_start, day_end)
    if pre:
        return jsonify(ok=False, errors=pre), 400

    places: list[dict] = []
    start_pt = _locate("Starting location", [f"{start_loc}, {city}".strip(", "), start_loc], errors, places)
    end_pt = start_pt if end_loc == start_loc else _locate(
        "Ending location", [f"{end_loc}, {city}".strip(", "), end_loc], errors, places
    )
    if end_loc == start_loc and start_pt:
        places.append({**places[0], "label": "Ending location"})
    stop_pts = [_locate(s.name, q, errors, places) for s, q in zip(stops, stop_queries)]
    if errors:
        return jsonify(ok=False, errors=errors), 400

    coords = [start_pt, *stop_pts, end_pt]
    matrix, source, warning = travel.travel_matrix(coords, mode)
    result = planner.solve(stops, breaks, matrix, day_start, day_end)

    payload = {
        "ok": True,
        "feasible": result.feasible,
        "problems": result.problems,
        "suggestions": result.suggestions,
        "warning": warning,
        "travel_source": source,
        "places": places,
    }
    if result.feasible:
        payload.update(
            events=[e.__dict__ for e in result.events],
            order=result.order,
            finish=result.finish,
            total_travel=result.total_travel,
            total_wait=result.total_wait,
            day_start=day_start,
            day_end=day_end,
            route=[
                {"name": "Start", "lat": start_pt[0], "lon": start_pt[1]},
                *[
                    {"name": stops[e.stop_index].name, "lat": stop_pts[e.stop_index][0],
                     "lon": stop_pts[e.stop_index][1]}
                    for e in result.events if e.kind == "visit"
                ],
                {"name": "End", "lat": end_pt[0], "lon": end_pt[1]},
            ],
        )
    return jsonify(payload)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=bool(os.environ.get("DEBUG")))
