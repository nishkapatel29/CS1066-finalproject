import itertools
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from planner import Break, Stop, evaluate_order, solve, fmt  # noqa: E402

H = 60


def flat(n, minutes):
    """Travel matrix with the same time between every pair of distinct nodes."""
    return [[0 if i == j else minutes for j in range(n + 2)] for i in range(n + 2)]


def brute(stops, breaks, travel, ds, de):
    items = [("stop", i) for i in range(len(stops))] + [("break", j) for j in range(len(breaks))]
    best = None
    for perm in itertools.permutations(items):
        p = evaluate_order(stops, breaks, travel, ds, de, list(perm))
        if p.feasible and (best is None or (p.finish, p.total_travel) < (best.finish, best.total_travel)):
            best = p
    return best


# ---- hand-computed checker cases
def test_checker_simple_chain():
    stops = [Stop("Museum", 9 * H, 17 * H, 60), Stop("Park", 6 * H, 20 * H, 30)]
    p = evaluate_order(stops, [], flat(2, 10), 9 * H, 18 * H, [("stop", 0), ("stop", 1)])
    # 9:00 +10 travel -> museum 9:10-10:10, +10 -> park 10:20-10:50, +10 home 11:00
    assert p.feasible and p.finish == 11 * H and p.total_travel == 30 and p.total_wait == 0


def test_checker_waits_for_opening():
    stops = [Stop("Cafe", 10 * H, 17 * H, 30)]
    p = evaluate_order(stops, [], flat(1, 10), 9 * H, 18 * H, [("stop", 0)])
    assert p.feasible and p.total_wait == 50  # arrive 9:10, opens 10:00
    assert p.finish == 10 * H + 30 + 10


def test_checker_misses_closing():
    stops = [Stop("Museum", 9 * H, 10 * H, 60)]
    p = evaluate_order(stops, [], flat(1, 10), 9 * H, 18 * H, [("stop", 0)])
    assert not p.feasible and "closes" in p.problems[0]


def test_reservation_is_exact_and_late_arrival_fails():
    stops = [Stop("Dinner", 17 * H, 23 * H, 90, reservation=19 * H)]
    p = evaluate_order(stops, [], flat(1, 10), 9 * H, 22 * H, [("stop", 0)])
    assert p.feasible
    visit = [e for e in p.events if e.kind == "visit"][0]
    assert visit.start == 19 * H
    late = [[0, 11 * H, 0], [11 * H, 0, 10], [0, 10, 0]]  # 11h trip: arrive 20:00
    p2 = evaluate_order(stops, [], late, 9 * H, 23 * H, [("stop", 0)])
    assert not p2.feasible and "reservation" in p2.problems[0]


def test_day_end_enforced():
    stops = [Stop("A", 0, 24 * H, 60)]
    p = evaluate_order(stops, [], flat(1, 30), 9 * H, 10 * H, [("stop", 0)])
    assert not p.feasible and "after the day ends" in p.problems[0]


# ---- solver
def test_solver_orders_by_geography():
    # line: start(0) - A(1) - B(2) - C(3) - end(0 again); travel = distance
    pos = [0, 10, 20, 30, 0]
    travel = [[abs(a - b) for b in pos] for a in pos]
    stops = [Stop(n, 0, 24 * H, 10) for n in "ABC"]
    # shuffle input order so the solver has to find A,B,C
    shuffled = [stops[2], stops[0], stops[1]]
    pos2 = [0, 30, 10, 20, 30]
    travel2 = [[abs(a - b) for b in pos2] for a in pos2]
    p = solve(shuffled, [], travel2, 9 * H, 18 * H)
    assert p.feasible and p.order == ["A", "B", "C"] and p.total_travel == 30


def test_solver_respects_time_windows_over_geography():
    # B is closer but only opens late, so visiting A first is required
    stops = [Stop("A", 9 * H, 12 * H, 60), Stop("B", 14 * H, 18 * H, 60)]
    p = solve(list(reversed(stops)), [], flat(2, 10), 9 * H, 20 * H)
    assert p.feasible and p.order == ["A", "B"]


def test_lunch_break_goes_in_window_and_keeps_location():
    stops = [Stop("A", 9 * H, 17 * H, 60), Stop("B", 9 * H, 17 * H, 60)]
    lunch = Break("Lunch", 12 * H, 14 * H, 45)
    p = solve(stops, [lunch], flat(2, 15), 9 * H, 18 * H)
    assert p.feasible
    b = [e for e in p.events if e.kind == "break"][0]
    assert 12 * H <= b.start and b.end <= 14 * H
    # no travel inserted around the break: gap-free chain of events
    for prev, nxt in zip(p.events, p.events[1:]):
        assert prev.end == nxt.start


def test_infeasible_reports_and_suggests():
    stops = [Stop(n, 9 * H, 20 * H, 4 * H) for n in "ABC"]
    p = solve(stops, [], flat(3, 20), 9 * H, 18 * H)
    assert not p.feasible and p.problems
    assert any("Removing" in s for s in p.suggestions)


def test_validation_messages():
    assert not solve([], [], flat(0, 0), 9 * H, 18 * H).feasible
    s = [Stop("A", 10 * H, 11 * H, 120)]
    p = solve(s, [], flat(1, 5), 9 * H, 18 * H)
    assert not p.feasible and "doesn't fit" in p.problems[0]
    p = solve([Stop("A", 0, 24 * H, 5)], [], flat(1, 5), 18 * H, 9 * H)
    assert "end after it starts" in p.problems[0]


def test_matches_brute_force_on_random_instances():
    rng = random.Random(1066)
    checked = 0
    for _ in range(150):
        n = rng.randint(1, 5)
        nb = rng.randint(0, 2)
        stops = []
        for i in range(n):
            o = rng.randint(8, 13) * H
            c = o + rng.randint(2, 9) * H
            v = rng.choice([30, 45, 60, 90])
            res = rng.choice([None, None, None, o + 30])
            stops.append(Stop(f"S{i}", o, c, v, res))
        breaks = [Break(f"B{j}", 11 * H + 30 * j, 14 * H + 60 * j, 30) for j in range(nb)]
        pts = [(rng.random() * 40, rng.random() * 40) for _ in range(n + 2)]
        travel = [[round(abs(a[0] - b[0]) + abs(a[1] - b[1])) for b in pts] for a in pts]
        ds, de = 9 * H, rng.choice([16, 18, 20]) * H
        want = brute(stops, breaks, travel, ds, de)
        got = solve(stops, breaks, travel, ds, de, diagnose=False)
        if want is None:
            assert not got.feasible
        else:
            assert got.feasible
            assert (got.finish, got.total_travel) == (want.finish, want.total_travel)
            checked += 1
    assert checked > 30


def test_twelve_stops_with_breaks_runs_fast():
    rng = random.Random(7)
    n = 12
    stops = [Stop(f"S{i}", 8 * H, 22 * H, 30) for i in range(n)]
    pts = [(rng.random() * 30, rng.random() * 30) for _ in range(n + 2)]
    travel = [[round(abs(a[0] - b[0]) + abs(a[1] - b[1])) // 3 for b in pts] for a in pts]
    breaks = [Break("Lunch", 12 * H, 15 * H, 45), Break("Dinner", 17 * H, 20 * H, 60), Break("Coffee", 9 * H, 21 * H, 20)]
    t0 = time.time()
    p = solve(stops, breaks, travel, 8 * H, 23 * H)
    assert p.feasible
    assert time.time() - t0 < 30
    print("12 stops + 3 breaks:", round(time.time() - t0, 1), "s")


def test_fmt():
    assert fmt(9 * H + 5) == "09:05"


# ---- independent reference (does not use planner.evaluate_order)
def reference_finish(stops, breaks, travel, ds, de, perm):
    """Re-simulate an order from scratch with a differently written loop. Returns finish or None."""
    t, here, n = ds, 0, len(stops)
    for kind, i in perm:
        if kind == "break":
            b = breaks[i]
            t = max(t, b.earliest) + b.duration
            if t > b.latest_end:
                return None
        else:
            s = stops[i]
            t += travel[here][i + 1]
            here = i + 1
            if s.reservation is not None:
                if t > s.reservation or s.reservation < s.opens:
                    return None
                t = s.reservation
            t = max(t, s.opens) + s.visit
            if t > s.closes:
                return None
    t += travel[here][n + 1]
    return t if t <= de else None


def test_independent_reference_with_asymmetric_travel():
    rng = random.Random(42)
    hits = 0
    for _ in range(120):
        n, nb = rng.randint(1, 6), rng.randint(0, 2)
        stops = []
        for i in range(n):
            o = rng.randint(8, 14) * H
            v = rng.choice([0, 15, 45, 90])
            stops.append(Stop(f"S{i}", o, o + rng.randint(2, 8) * H, v, rng.choice([None, None, o + 15])))
        breaks = [Break(f"B{j}", 11 * H, 15 * H + 60 * j, 30) for j in range(nb)]
        travel = [[0 if a == b else rng.randint(1, 60) for b in range(n + 2)] for a in range(n + 2)]  # asymmetric
        ds, de = 8 * H, 21 * H
        items = [("stop", i) for i in range(n)] + [("break", j) for j in range(nb)]
        fins = [f for p in itertools.permutations(items) if (f := reference_finish(stops, breaks, travel, ds, de, list(p))) is not None]
        got = solve(stops, breaks, travel, ds, de, diagnose=False)
        if fins:
            assert got.feasible and got.finish == min(fins)
            hits += 1
        else:
            assert not got.feasible
    assert hits > 20


def test_conflicting_reservations_infeasible():
    stops = [Stop("A", 9 * H, 20 * H, 120, 12 * H), Stop("B", 9 * H, 20 * H, 120, 13 * H)]
    assert not solve(stops, [], flat(2, 10), 9 * H, 20 * H, diagnose=False).feasible


def test_same_start_end_and_zero_visit():
    p = solve([Stop("A", 0, 24 * H, 0)], [], flat(1, 10), 9 * H, 12 * H)
    assert p.feasible and p.finish == 9 * H + 20
