"""One-day trip planner: finds the visiting order that gets you back earliest.

All times are minutes since midnight. Travel times are minutes.

Travel matrix layout: index 0 = day start location, 1..n = stops (in the order
given), n+1 = day end location.

Rules
-----
* A stop can be entered once you arrive; if it hasn't opened you wait.
* The visit must finish by closing time.
* A fixed reservation means the visit starts exactly at that time (you must
  arrive no later, and the reservation must fall inside opening hours).
* A break (lunch, coffee, ...) has no location: it happens wherever you are,
  inside its allowed window, and the next trip starts from that same place.
* Goal: every stop and break done, home by the day's end. Among valid plans we
  pick the earliest return, then the least total travel.

Algorithm: Held-Karp style dynamic programming over (set of things done,
last real location). Because waiting is allowed and travel times are fixed,
arriving earlier is never worse, so keeping only the earliest time per state
is exact. Cost is O(2^k * k^2) for k stops+breaks, fine for ~12 stops.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

MAX_STOPS = 12
MAX_BREAKS = 4


@dataclass
class Stop:
    name: str
    opens: int
    closes: int
    visit: int
    reservation: Optional[int] = None


@dataclass
class Break:
    name: str
    earliest: int  # window start
    latest_end: int  # must be finished by this time
    duration: int


@dataclass
class Event:
    kind: str  # "travel" | "wait" | "visit" | "break"
    name: str
    start: int
    end: int
    detail: str = ""
    stop_index: Optional[int] = None  # index into stops for visit events


@dataclass
class Plan:
    feasible: bool
    events: list[Event] = field(default_factory=list)
    order: list[str] = field(default_factory=list)
    finish: Optional[int] = None  # arrival at the end location
    total_travel: int = 0
    total_wait: int = 0
    problems: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)


def fmt(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    return f"{h:02d}:{m:02d}"


# ---------------------------------------------------------------- checking
def _visit_start(stop: Stop, arrive: int) -> Optional[int]:
    """When the visit would begin, or None if impossible."""
    if stop.reservation is not None:
        if arrive > stop.reservation or stop.reservation < stop.opens:
            return None
        begin = stop.reservation
    else:
        begin = max(arrive, stop.opens)
    if begin + stop.visit > stop.closes:
        return None
    return begin


def _break_start(brk: Break, now: int) -> Optional[int]:
    begin = max(now, brk.earliest)
    if begin + brk.duration > brk.latest_end:
        return None
    return begin


def evaluate_order(stops, breaks, travel, day_start, day_end, order):
    """Check one proposed order. ``order`` is a list of ("stop", i) / ("break", j).

    Returns a Plan (feasible or not, with the first reason it fails)."""
    n = len(stops)
    t, loc = day_start, 0
    events: list[Event] = []
    total_travel = total_wait = 0

    def fail(msg):
        return Plan(False, problems=[msg])

    for kind, idx in order:
        if kind == "break":
            brk = breaks[idx]
            begin = _break_start(brk, t)
            if begin is None:
                return fail(
                    f"{brk.name} can't fit in its window "
                    f"({fmt(brk.earliest)}–{fmt(brk.latest_end)}) at this point."
                )
            if begin > t:
                events.append(Event("wait", f"Wait for {brk.name}", t, begin))
                total_wait += begin - t
            events.append(Event("break", brk.name, begin, begin + brk.duration))
            t = begin + brk.duration
            continue

        stop = stops[idx]
        hop = travel[loc][idx + 1]
        if hop:
            events.append(Event("travel", f"To {stop.name}", t, t + hop))
        total_travel += hop
        arrive = t + hop
        begin = _visit_start(stop, arrive)
        if begin is None:
            return fail(_why_stop_fails(stop, arrive))
        if begin > arrive:
            events.append(Event("wait", f"Wait at {stop.name}", arrive, begin))
            total_wait += begin - arrive
        events.append(
            Event(
                "visit", stop.name, begin, begin + stop.visit,
                detail="Reservation" if stop.reservation is not None else "",
                stop_index=idx,
            )
        )
        t, loc = begin + stop.visit, idx + 1

    hop = travel[loc][n + 1]
    if hop:
        events.append(Event("travel", "To end location", t, t + hop))
    total_travel += hop
    finish = t + hop
    if finish > day_end:
        return fail(f"You'd get back at {fmt(finish)}, after the day ends at {fmt(day_end)}.")
    return Plan(
        True, events=events, finish=finish,
        order=[stops[i].name if k == "stop" else breaks[i].name for k, i in order],
        total_travel=total_travel, total_wait=total_wait,
    )


def _why_stop_fails(stop: Stop, arrive: int) -> str:
    if stop.reservation is not None:
        if stop.reservation < stop.opens:
            return f"{stop.name}: reservation ({fmt(stop.reservation)}) is before it opens ({fmt(stop.opens)})."
        if arrive > stop.reservation:
            return f"{stop.name}: you'd arrive at {fmt(arrive)}, after your {fmt(stop.reservation)} reservation."
    return (
        f"{stop.name}: arriving {fmt(arrive)} leaves no time for a {stop.visit} min visit "
        f"before it closes at {fmt(stop.closes)}."
    )


# ----------------------------------------------------------------- solving
def _validate(stops, breaks, travel, day_start, day_end) -> list[str]:
    problems = []
    n = len(stops)
    if n == 0:
        problems.append("Add at least one destination.")
    if n > MAX_STOPS:
        problems.append(f"Too many destinations ({n}). The limit is {MAX_STOPS}.")
    if len(breaks) > MAX_BREAKS:
        problems.append(f"Too many breaks ({len(breaks)}). The limit is {MAX_BREAKS}.")
    if day_end <= day_start:
        problems.append("The day must end after it starts.")
    if len(travel) != n + 2 or any(len(r) != n + 2 for r in travel):
        problems.append("Travel-time matrix has the wrong size.")
    for s in stops:
        if s.visit < 0:
            problems.append(f"{s.name}: visit time can't be negative.")
        if s.closes <= s.opens:
            problems.append(f"{s.name}: closing time must be after opening time.")
        if s.opens + s.visit > s.closes:
            problems.append(f"{s.name}: a {s.visit} min visit doesn't fit in its opening hours.")
        if s.reservation is not None and not (s.opens <= s.reservation and s.reservation + s.visit <= s.closes):
            problems.append(f"{s.name}: the reservation ({fmt(s.reservation)}) isn't inside its opening hours.")
    for b in breaks:
        if b.earliest + b.duration > b.latest_end:
            problems.append(f"{b.name}: window is shorter than the break.")
    return problems


def _search(stops, breaks, travel, day_start, day_end):
    """DP. Returns best (order, finish, travel) or None."""
    n, nb = len(stops), len(breaks)
    k = n + nb
    full = (1 << k) - 1
    START = -1
    # states[mask][loc] = (time, travel_so_far, prev_mask, prev_loc, item)
    states: list[dict] = [dict() for _ in range(full + 1)]
    states[0][START] = (day_start, 0, None, None, None)

    for mask in range(full + 1):
        layer = states[mask]
        if not layer:
            continue
        for loc, (t, trav, _pm, _pl, _it) in layer.items():
            li = 0 if loc == START else loc + 1
            for item in range(k):
                bit = 1 << item
                if mask & bit:
                    continue
                if item < n:
                    hop = travel[li][item + 1]
                    begin = _visit_start(stops[item], t + hop)
                    if begin is None:
                        continue
                    nt, nloc, ntrav = begin + stops[item].visit, item, trav + hop
                else:
                    begin = _break_start(breaks[item - n], t)
                    if begin is None:
                        continue
                    nt, nloc, ntrav = begin + breaks[item - n].duration, loc, trav
                # cheap prune: must still be able to get home
                home = travel[0 if nloc == START else nloc + 1][n + 1]
                if nt + home > day_end:
                    continue
                nmask = mask | bit
                cur = states[nmask].get(nloc)
                if cur is None or (nt, ntrav) < (cur[0], cur[1]):
                    states[nmask][nloc] = (nt, ntrav, mask, loc, item)

    best = None
    for loc, (t, trav, *_rest) in states[full].items():
        li = 0 if loc == START else loc + 1
        fin = t + travel[li][n + 1]
        total = trav + travel[li][n + 1]
        if fin <= day_end and (best is None or (fin, total) < (best[0], best[1])):
            best = (fin, total, loc)
    if best is None:
        return None

    order = []
    mask, loc = full, best[2]
    while mask:
        _t, _tr, pm, pl, item = states[mask][loc]
        order.append(("stop", item) if item < n else ("break", item - n))
        mask, loc = pm, pl
    order.reverse()
    return order


def solve(stops, breaks, travel, day_start, day_end, diagnose=True) -> Plan:
    problems = _validate(stops, breaks, travel, day_start, day_end)
    if problems:
        return Plan(False, problems=problems)

    order = _search(stops, breaks, travel, day_start, day_end)
    if order is not None:
        return evaluate_order(stops, breaks, travel, day_start, day_end, order)

    plan = Plan(False, problems=["No order of these destinations fits within your constraints."])
    if diagnose:
        plan.suggestions = _suggest(stops, breaks, travel, day_start, day_end)
    return plan


def _suggest(stops, breaks, travel, day_start, day_end) -> list[str]:
    """Help the user fix an impossible day: which single stop/break removal works?"""
    n = len(stops)
    out = []
    # stops that are impossible even on their own
    for i, s in enumerate(stops):
        t = day_start + travel[0][i + 1]
        begin = _visit_start(s, t)
        if begin is None:
            out.append(_why_stop_fails(s, t) + " (even if it were your first stop)")
            continue
        if begin + s.visit + travel[i + 1][n + 1] > day_end:
            out.append(f"{s.name} alone makes you return after the day ends at {fmt(day_end)}.")
    # drop-one analysis
    for i, s in enumerate(stops):
        keep = [j for j in range(n) if j != i]
        idx = [0] + [j + 1 for j in keep] + [n + 1]
        sub_travel = [[travel[a][b] for b in idx] for a in idx]
        if _search([stops[j] for j in keep], breaks, sub_travel, day_start, day_end) is not None:
            out.append(f"Removing {s.name} would make the day work.")
    for j, b in enumerate(breaks):
        rest = breaks[:j] + breaks[j + 1:]
        if _search(stops, rest, travel, day_start, day_end) is not None:
            out.append(f"Removing the {b.name} break would make the day work.")
    return out
