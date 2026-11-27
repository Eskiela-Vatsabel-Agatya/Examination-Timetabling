import os
import random
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from generator.generate_enrollment import course_codes, generate_enrollment  # noqa: E402
from timetabling import ALGORITHMS, is_proper_coloring, lower_bound, run_algorithm  # noqa: E402
from timetabling.backtracking import m_coloring  # noqa: E402
from timetabling.branch_and_bound import branch_and_bound  # noqa: E402
from timetabling.graph import ConflictGraph, greedy_clique, welsh_powell_order  # noqa: E402
from timetabling.greedy import greedy_with_order  # noqa: E402
from timetabling.io import (graph_from_rows, read_enrollment_csv, read_toronto,  # noqa: E402
                            slot_calendar, write_schedule_csv)
from timetabling.validate import count_slots  # noqa: E402

TOY = os.path.join(ROOT, "data", "sample", "toy.csv")
PATH4 = os.path.join(ROOT, "data", "sample", "path4.csv")
EXACT = ("brute", "backtracking", "bnb")


def random_graph(n, p, seed):
    rng = random.Random(seed)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < p]
    return ConflictGraph.from_edges(n, edges, name=f"r{n}-{p}-{seed}")


# ------------------------------------------------------------------ parsing / graph
def test_csv_parsing_toy():
    g = read_enrollment_csv(TOY)
    assert g.labels == ["ALG", "BD", "KAL", "FIS", "WEB"]
    assert g.n == 5 and g.num_edges == 5
    assert g.num_students == 5 and g.num_enrollments == 10
    names = {frozenset((g.labels[u], g.labels[v])) for u, v in g.edges()}
    assert names == {frozenset(p) for p in [("ALG", "BD"), ("BD", "KAL"), ("KAL", "FIS"),
                                             ("FIS", "WEB"), ("WEB", "ALG")]}
    assert g.density == pytest.approx(0.5)
    assert all(d == 2 for d in g.degrees)


def test_csv_header_blank_lines_and_weights(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text("student_id,course_code\n1,A\n1,B\n\n2,A\n2,B\n2,B\n3,C\n", encoding="utf-8")
    g = read_enrollment_csv(str(p))
    assert g.labels == ["A", "B", "C"]
    assert g.num_edges == 1
    assert g.weights[(0, 1)] == 2  # two students share A and B; duplicate B counted once
    assert g.adj[2] == set()


def test_toronto_parsing(tmp_path):
    (tmp_path / "x.crs").write_text("0001 2\n0002 3\n0003 2\n0004 0\n", encoding="ascii")
    # blank line, trailing spaces, duplicated exam on one line
    (tmp_path / "x.stu").write_text("0001 0002 \n\n0002 0003 0002\n0001 0002\n0003\n",
                                    encoding="ascii")
    g = read_toronto(str(tmp_path / "x"))
    assert g.labels == ["1", "2", "3", "4"]
    assert g.num_students == 4
    assert g.num_enrollments == 7
    assert g.num_edges == 2
    assert g.weights[(0, 1)] == 2 and g.weights[(1, 2)] == 1
    assert g.adj[3] == set()  # exam with no students stays as an isolated vertex


def test_adjacency_matrix_matches_sets():
    g = read_enrollment_csv(TOY)
    mat = g.adjacency_matrix()
    for u in range(g.n):
        for v in range(g.n):
            assert mat[u][v] == (v in g.adj[u])


def test_clique_lower_bound_is_a_clique():
    for seed in range(20):
        g = random_graph(12, 0.5, seed)
        c = greedy_clique(g)
        for i in range(len(c)):
            for j in range(i + 1, len(c)):
                assert c[j] in g.adj[c[i]]
    assert lower_bound(read_enrollment_csv(TOY)) == 2


def test_welsh_powell_order_ties_by_index():
    g = read_enrollment_csv(PATH4)
    assert [g.labels[v] for v in welsh_powell_order(g)] == ["2", "3", "1", "4"]


# ------------------------------------------------------------------ toy examples (E0)
@pytest.mark.parametrize("algo", ALGORITHMS)
def test_toy_all_methods_three_slots(algo):
    g = read_enrollment_csv(TOY)
    r = run_algorithm(algo, g, timeout=30)
    assert is_proper_coloring(g, r.coloring)
    assert r.slots == 3
    if algo in EXACT:
        assert r.optimal_proven


def test_toy_greedy_matches_walkthrough():
    g = read_enrollment_csv(TOY)
    r = run_algorithm("greedy", g)
    assert r.schedule(g.labels) == {"ALG": 1, "BD": 2, "KAL": 1, "FIS": 2, "WEB": 3}


def test_path_greedy_weakness():
    g = read_enrollment_csv(PATH4)
    idx = {lab: i for i, lab in enumerate(g.labels)}
    bad = greedy_with_order(g, [idx[x] for x in ["1", "4", "2", "3"]])
    assert is_proper_coloring(g, bad.coloring) and bad.slots == 3
    for algo in EXACT:
        r = run_algorithm(algo, g, timeout=30)
        assert r.slots == 2 and r.optimal_proven


def test_m_coloring_decision_version():
    g = read_enrollment_csv(TOY)  # odd cycle C5
    col, _ = m_coloring(g, 2)
    assert col is None
    col, st = m_coloring(g, 3)
    assert col is not None and is_proper_coloring(g, col)
    assert st["nodes"] >= g.n


# ------------------------------------------------------------------ agreement on random graphs
@pytest.mark.parametrize("seed", range(36))
def test_exact_methods_agree_on_random_small_graphs(seed):
    rng = random.Random(seed)
    n = rng.randint(3, 9)
    p = rng.choice([0.2, 0.35, 0.5, 0.65, 0.8])
    g = random_graph(n, p, 1000 + seed)
    res = {a: run_algorithm(a, g, timeout=60) for a in ALGORITHMS}
    for a, r in res.items():
        assert is_proper_coloring(g, r.coloring), a
        assert count_slots(r.coloring) == r.slots, a
    opt = res["brute"].slots
    assert res["brute"].optimal_proven
    for a in ("backtracking", "bnb"):
        assert res[a].optimal_proven and res[a].slots == opt, a
    for a in ("greedy", "greedy-natural"):
        assert res[a].slots >= opt
    assert lower_bound(g) <= opt


@pytest.mark.parametrize("seed", range(5))
def test_natural_order_exact_methods(seed):
    g = random_graph(9, 0.5, seed)
    opt = run_algorithm("brute", g).slots
    for a in ("backtracking", "bnb"):
        r = run_algorithm(a, g, order="natural")
        assert r.slots == opt and r.optimal_proven


def test_brute_force_skips_large_graphs():
    g = random_graph(11, 0.3, 1)
    r = run_algorithm("brute", g)
    assert r.skipped and r.coloring is None


def test_empty_and_edgeless_graphs():
    g0 = ConflictGraph.from_edges(0, [])
    g1 = ConflictGraph.from_edges(4, [])
    for a in ALGORITHMS:
        r0 = run_algorithm(a, g0)
        assert r0.slots == 0
        r1 = run_algorithm(a, g1)
        assert r1.slots == 1 and is_proper_coloring(g1, r1.coloring)


# ------------------------------------------------------------------ branch and bound specifics
def test_bnb_is_least_cost_order():
    """E-nodes must be popped in non-decreasing cost order (least-cost search)."""
    for seed in range(10):
        g = random_graph(9, 0.5, seed)
        events = []
        branch_and_bound(g, trace=events.append)
        costs = [e["cost"] for e in events if e["kind"] == "enode"]
        assert costs == sorted(costs)
        lb = next(e["lb"] for e in events if e["kind"] == "start")
        assert all(c >= lb for c in costs)


def test_bnb_toy_trace_prunes_at_greedy_bound():
    g = read_enrollment_csv(TOY)
    events = []
    r = branch_and_bound(g, trace=events.append)
    assert r.slots == 3 and r.optimal_proven
    prunes = [e for e in events if e["kind"] == "prune"]
    assert prunes and all(e["cost"] >= 3 for e in prunes)
    assert events[-1]["kind"] == "empty"  # queue exhausted -> greedy optimal


def test_bnb_symmetry_breaking_root_has_one_child():
    g = random_graph(8, 0.6, 3)
    events = []
    branch_and_bound(g, trace=events.append)
    pushes = [e for e in events if e["kind"] == "push" and e["parent"] == 0]
    if any(e["kind"] == "enode" for e in events):
        assert len(pushes) == 1 and pushes[0]["color"] == 1


# ------------------------------------------------------------------ timeouts
def _hard_graph():
    rows = generate_enrollment(60, 300, 2, 4, seed=4)
    return graph_from_rows(rows, name="hard", labels=course_codes(60))


@pytest.mark.parametrize("algo", ["backtracking", "bnb"])
def test_timeout_returns_valid_coloring(algo):
    g = _hard_graph()
    r = run_algorithm(algo, g, timeout=0.2)
    assert is_proper_coloring(g, r.coloring)
    assert r.slots <= run_algorithm("greedy", g).slots
    if r.timed_out:
        assert not r.optimal_proven
    assert r.time_ms < 5000


def test_brute_force_timeout_returns_valid_coloring():
    g = ConflictGraph.from_edges(10, [(u, v) for u in range(10) for v in range(u + 1, 10)])
    r = run_algorithm("brute", g, timeout=0.2)
    assert r.timed_out and not r.optimal_proven
    assert is_proper_coloring(g, r.coloring)


def test_bnb_live_node_limit():
    g = _hard_graph()
    r = branch_and_bound(g, timeout=30, max_live=50)
    assert is_proper_coloring(g, r.coloring)
    if not r.optimal_proven:
        assert r.timed_out and "live-node limit" in r.note


# ------------------------------------------------------------------ generator / io
def test_generator_is_seeded_and_in_range():
    a = generate_enrollment(20, 50, 3, 6, seed=7)
    b = generate_enrollment(20, 50, 3, 6, seed=7)
    c = generate_enrollment(20, 50, 3, 6, seed=8)
    assert a == b and a != c
    per = {}
    for s, code in a:
        per.setdefault(s, []).append(code)
    assert len(per) == 50
    assert all(3 <= len(v) <= 6 and len(set(v)) == len(v) for v in per.values())


def test_schedule_csv_and_calendar(tmp_path):
    g = read_enrollment_csv(TOY)
    r = run_algorithm("bnb", g)
    cal = slot_calendar(r.slots, "2026-12-04", "08:00,13:00")  # Friday
    assert cal == ["2026-12-04 08:00", "2026-12-04 13:00", "2026-12-07 08:00"]
    out = tmp_path / "s.csv"
    write_schedule_csv(str(out), g, r.coloring, cal)
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0] == "course_code,slot,date_time" and len(lines) == 6


def test_cli_compare_runs(capsys):
    import main as cli
    assert cli.main(["compare", "--input", TOY, "--timeout", "10"]) == 0
    out = capsys.readouterr().out
    assert "Branch and Bound" in out and "Backtracking" in out
