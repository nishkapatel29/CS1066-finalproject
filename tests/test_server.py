import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

import app as server  # noqa: E402
import travel  # noqa: E402

PLACES = {
    "hotel": (42.350, -71.070), "common": (42.355, -71.066),
    "mfa": (42.339, -71.094), "gardner": (42.338, -71.099),
}


@pytest.fixture
def client(monkeypatch):
    def fake_geocode(q):
        for key, (lat, lon) in PLACES.items():
            if key in q.lower().replace(" ", ""):
                return lat, lon, q
        raise travel.GeocodeError(f"Couldn't find “{q}”.")
    monkeypatch.setattr(travel, "geocode", fake_geocode)
    monkeypatch.setattr(travel, "routed_matrix", lambda c, m="car": travel.estimate_matrix(c, m))
    return server.app.test_client()


def body(**over):
    b = {
        "city": "", "mode": "car",
        "day": {"start_location": "hotel", "end_location": "", "start_time": "09:00", "end_time": "20:00"},
        "stops": [
            {"name": "common", "address": "", "opens": "06:00", "closes": "23:00", "visit": 60, "reservation": ""},
            {"name": "mfa", "address": "", "opens": "10:00", "closes": "17:00", "visit": 120, "reservation": "11:00"},
        ],
        "breaks": [{"name": "Lunch", "earliest": "12:00", "latest_end": "14:00", "duration": 45}],
    }
    b.update(over)
    return b


def test_happy_path(client):
    r = client.post("/api/plan", json=body())
    d = r.get_json()
    assert r.status_code == 200 and d["ok"] and d["feasible"]
    visits = [e for e in d["events"] if e["kind"] == "visit"]
    assert [v["name"] for v in visits] == ["common", "mfa"]
    assert visits[1]["start"] == 11 * 60  # reservation honoured
    assert d["route"][0]["name"] == "Start" and d["route"][-1]["name"] == "End"


def test_unknown_place_is_reported(client):
    b = body()
    b["stops"][0]["name"] = "atlantis"
    r = client.post("/api/plan", json=b)
    assert r.status_code == 400 and any("atlantis" in e for e in r.get_json()["errors"])


def test_impossible_day_gives_reasons(client):
    b = body()
    b["day"]["end_time"] = "11:30"
    d = client.post("/api/plan", json=b).get_json()
    assert d["ok"] and not d["feasible"] and d["problems"]


def test_bad_input_validation(client):
    b = body()
    b["stops"][0]["opens"] = "25:99"
    b["stops"][1]["visit"] = "abc"
    errs = client.post("/api/plan", json=b).get_json()["errors"]
    assert len(errs) >= 2


def test_too_many_stops(client):
    b = body(stops=[{"name": "common", "opens": "06:00", "closes": "23:00", "visit": 5, "reservation": ""}] * 13)
    r = client.post("/api/plan", json=b)
    assert r.status_code == 400 and any("limit" in e for e in r.get_json()["errors"])


def test_routing_failure_falls_back_to_estimate(monkeypatch):
    import requests
    def boom(*a, **k):
        raise requests.ConnectionError("down")
    monkeypatch.setattr(travel, "routed_matrix", boom)
    m, src, warn = travel.travel_matrix([(42.35, -71.07), (42.34, -71.09)], "foot")
    assert src == "estimate" and warn and m[0][1] > 0 and m[0][0] == 0


def test_haversine_sanity():
    # Boston -> NYC is about 306 km
    assert 300 < travel.haversine_km((42.3601, -71.0589), (40.7128, -74.0060)) < 312


def test_routing_response_parsing(monkeypatch):
    class R:
        def raise_for_status(self): pass
        def json(self): return {"code": "Ok", "durations": [[0, 125.0], [610.0, 0]]}
    monkeypatch.setattr(travel.requests, "get", lambda *a, **k: R())
    assert travel.routed_matrix([(42.0, -71.0), (42.1, -71.1)], "car") == [[0, 3], [11, 0]]


def test_routing_no_route_falls_back(monkeypatch):
    class R:
        def raise_for_status(self): pass
        def json(self): return {"code": "Ok", "durations": [[0, None], [None, 0]]}
    monkeypatch.setattr(travel.requests, "get", lambda *a, **k: R())
    m, src, warn = travel.travel_matrix([(42.0, -71.0), (42.1, -71.1)], "foot")
    assert src == "estimate" and warn
