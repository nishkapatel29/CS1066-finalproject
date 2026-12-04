# Daytrip Planner (CS1066 final project)

Plan one day of sightseeing. Enter up to 12 destinations with opening hours, visit lengths and optional fixed
reservations, plus optional meal/rest breaks. The planner finds the visiting order that gets you back to your end
location **earliest** (ties broken by least travel time) using real travel times, and shows a timeline, a map,
and PDF/print + copy-as-text export. If the day can't work, it explains why and suggests what to remove.

## Run it
```bash
pip install -r requirements.txt
python app.py        # then open http://localhost:5000
python -m pytest tests
```

## How it works
- `planner.py`: the algorithm. Held-Karp dynamic programming over (set of stops/breaks done, current location),
  keeping the earliest time per state (exact, because waiting is allowed). Handles opening hours, waiting,
  reservations (visit starts exactly at the booking), and location-free breaks inside a time window.
  Also contains `evaluate_order`, a checker for a single proposed order, and failure diagnostics.
- `travel.py`: geocoding (OpenStreetMap Nominatim) and travel times (OSRM table API: car/bike/foot, no API key).
  If routing is unreachable, falls back to straight-line estimates and warns the user.
- `app.py`: Flask server (`POST /api/plan`) with input validation and error messages.
- `static/`: the UI (plain HTML/CSS/JS, Leaflet map, 12/24-hour toggle).
- `tests/`: algorithm tests (hand-computed cases + 150 random instances cross-checked against brute force),
  and server tests with the network stubbed.

## Limitations
- One day, one time zone. Times are local to the trip; multi-time-zone trips aren't supported.
- Max 12 destinations and 4 breaks per day.
- No public transit (no free global transit API). Choose driving, biking or walking.
- Travel times are not time-of-day aware (no rush-hour traffic).
- Map lines are straight lines between stops, not road geometry.
- Public OSM geocoding/routing servers are rate-limited and meant for light use.
