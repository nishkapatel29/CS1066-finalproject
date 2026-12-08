# Daytrip Planner

CS1066 final project, by Nishka Patel.

## Summary
Daytrip Planner is a web tool that plans one day of sightseeing. You enter a starting and ending location, the
day's start and end times, up to 12 destinations (each with opening hours, how long you want to stay, and an
optional fixed reservation), and optional breaks (lunch, dinner, coffee). The tool looks up real travel times
between all the places and finds the visiting order that gets you **back to your end location earliest**
(ties are broken by least time spent travelling). It shows a timeline, a map, and lets you print/save the plan
as a PDF or copy it as text. If the day is impossible (a place closes too early, a reservation can't be reached,
a place can't be found), it explains exactly why and suggests what to remove.

I built this because I currently plan trips by moving pins around in Google Maps to find the shortest route; this
automates that while respecting opening hours and reservations. The code was written with AI assistance (Claude),
and I reviewed and tested it (see Testing and Citations).

## Repository structure
```
app.py             Flask server: serves the page and the /api/plan endpoint (validation + orchestration)
planner.py         The algorithm: schedule checker, best-order search (dynamic programming), failure diagnostics
travel.py          Geocoding (place -> coordinates) and travel-time matrix, with straight-line fallback
static/            Front end: index.html, style.css, app.js (form, 12/24-hour time picker, timeline, map)
tests/             test_planner.py (algorithm), test_server.py (server + travel code, network stubbed)
journals/          Project journals 1-5 (problem, decomposition, peer/mentor feedback)
requirements.txt   Python dependencies (flask, requests)
```

## Setup and running
Requirements: Python 3.10+ and an internet connection. **No API key is needed** (it uses free OpenStreetMap
geocoding/routing and free map tiles).

```bash
pip install -r requirements.txt
python app.py
```
Then open http://localhost:5000. If port 5000 is busy, run `PORT=5001 python app.py` and open that port instead.

How to use: fill in the city, travel mode, start/end location and times; add destinations (name, optional address,
hours, stay length, optional reservation); optionally add breaks; click **Plan my day**. The first plan of a trip
takes several seconds because the free geocoding service is limited to one request per second.

## Testing
Run the automated tests with `python -m pytest tests` (25 tests, all passing).

**Algorithm tests (`tests/test_planner.py`)**
- Hand-computed cases for the one-day checker: chained visits, waiting for a place to open, missing a closing time,
  reservations (exact start, late arrival fails), day-end limit, breaks keeping your current location.
- Solver behaviour: picks the geographically shortest order, respects time windows over distance, places breaks
  inside their window, reports impossible days with reasons and "remove X" suggestions, validation messages.
- **Cross-checks against brute force:** the solver is compared with an exhaustive search of every order on 150
  random trips, and with a second, independently written reference simulator on 120 random trips with
  asymmetric travel times. Results (best finish time and travel time) match on all feasible cases and both agree
  on which trips are impossible.
- Edge cases: conflicting reservations, zero-minute visits, same start/end.
- Performance: 12 stops + 3 breaks solves in about 0.6 seconds.

**Server and travel tests (`tests/test_server.py`)**: a full request through `/api/plan` (with geocoding and routing
stubbed), unknown place, invalid times/numbers, too many stops, impossible day, parsing of a routing response,
fallback to estimates when routing fails or has no route, haversine distance sanity check.

**Manual UI checks (done in a browser)**: the form renders; "Plan my day" produces a timeline with the reservation
at its exact time and the break inside its window; the 12/24-hour toggle changes all displayed times; the
destination and break rows can be added and removed; the Driving/Biking/Walking buttons and Load example / Clear all
buttons work; the map shows numbered stops and the route line.
Checklist to repeat: (1) 12 AM and 12 PM display and save correctly, (2) tick/untick reservation, (3) make the day
too short and confirm an explanatory error appears, (4) enter a nonsense place name and confirm a "couldn't find" error.

**Not tested automatically**: the browser UI (no automated front-end tests), and live calls to the geocoding/routing
services (tests use stubs and saved-style responses; I verified live behaviour by running the app by hand).

## Known limitations and bugs
- One day and one time zone only. Multi-day trips and trips spanning time zones are not supported.
- A day that leaves the city (e.g. a side trip to another town) isn't handled specially: there is a single "city"
  field used to help find places, so far-away stops should be entered with full addresses.
- Up to 12 destinations and 4 breaks per day (runtime grows exponentially with the number of items).
- Driving, biking and walking only: no public transit, and travel times don't account for traffic or time of day.
- The map draws straight lines between stops, not the real road route.
- Free public services (OpenStreetMap geocoding, routing servers, map tiles) are rate-limited and meant for light
  use; they can be slow or temporarily unavailable. If routing is down the app falls back to rough straight-line
  estimates and warns you. Place lookup can pick the wrong match for ambiguous names: add an address or city.
- "Save as PDF" uses the browser's print dialog rather than generating a PDF file; there is no direct iMessage share
  (use "Copy as text").
- The plan minimises when you get home, not total time spent travelling; with waiting for opening times these can differ.

## Next steps
- Use AI to auto-fill destination details (opening hours, typical visit length) from a place name.
- Suggest additional things to do nearby (e.g. as an extra page of the export).
- Support multi-day trips (assigning destinations to days) and multiple time zones.
- Handle day trips to other cities and add public-transit estimates.
- Generate a real PDF and a shareable link; draw the actual road route on the map.
- Add automated browser tests and live integration tests; swap to a paid/keyed routing API for reliability.
- Speed up the search (pruning/heuristics) to allow more than 12 stops.

## Citations and external contributions
- **AI assistance:** the code in this repository was written with Claude (Anthropic) through Claude Code, guided by
  my design decisions from the journals; I reviewed, ran and tested it.
- **Algorithm:** the order search is a Held-Karp-style dynamic program for the travelling-salesman problem with time
  windows (M. Held and R. Karp, 1962), adapted to include waiting, reservations and breaks.
- **Geocoding:** [Nominatim](https://nominatim.org/), © OpenStreetMap contributors (ODbL).
- **Travel times:** [OSRM](https://project-osrm.org/) table API, served by routing.openstreetmap.de; road data © OpenStreetMap contributors.
- **Map library and tiles:** [Leaflet](https://leafletjs.com/); basemap tiles by Esri (fallback: OpenStreetMap France).
- **Frameworks:** [Flask](https://flask.palletsprojects.com/), [requests](https://requests.readthedocs.io/), pytest.
- Feedback that shaped the design came from my peers and my mentor George (see `journals/`).
