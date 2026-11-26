"""Command-line interface: exam timetabling as graph coloring.

Examples (run from the repository root):
    python main.py solve   --input data/sample/toy.csv --algo bnb
    python main.py solve   --input data/sample/toy.csv --algo greedy --output schedule.csv \
                           --start-date 2026-12-07 --slot-times "08:00,13:00"
    python main.py solve   --input data/sample/path4.csv --algo greedy --greedy-order 1,4,2,3
    python main.py compare --input data/sample/toy.csv --timeout 60
    python main.py solve   --toronto data/toronto/hec-s-92 --algo bnb
    python main.py stats   --toronto data/toronto/sta-f-83
"""

from __future__ import annotations

import argparse
import sys

from timetabling import ALGORITHMS, is_proper_coloring, run_algorithm
from timetabling.greedy import greedy_with_order
from timetabling.io import load_graph, slot_calendar, write_schedule_csv

LABELS = {
    "brute": "Brute force",
    "greedy": "Greedy (Welsh-Powell)",
    "greedy-natural": "Greedy (natural order)",
    "backtracking": "Backtracking",
    "bnb": "Branch and Bound (LC)",
}


def _add_input(p):
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--input", help="enrollment CSV (student_id,course_code)")
    g.add_argument("--toronto", help="Toronto instance prefix, e.g. data/toronto/hec-s-92")


def _opts(a) -> dict:
    o = {}
    if getattr(a, "order", None):
        o["order"] = a.order
    if getattr(a, "max_n", None):
        o["max_n"] = a.max_n
    return o


def cmd_solve(a) -> int:
    graph = load_graph(a.input, a.toronto)
    if a.greedy_order:
        idx = {lab: i for i, lab in enumerate(graph.labels)}
        order = [idx[x.strip()] for x in a.greedy_order.split(",")]
        res = greedy_with_order(graph, order, name="greedy-custom")
    else:
        res = run_algorithm(a.algo, graph, timeout=a.timeout, **_opts(a))
    if res.skipped:
        print(f"{LABELS.get(res.algorithm, res.algorithm)}: {res.note}")
        return 1
    assert is_proper_coloring(graph, res.coloring), "BUG: coloring has a clash"
    k = res.slots
    cal = slot_calendar(k, a.start_date, a.slot_times) if a.start_date else None
    print(f"Instance: {graph.name}  (n={graph.n} exams, |E|={graph.num_edges}, "
          f"density={graph.density:.3f})")
    print(f"Algorithm: {LABELS.get(res.algorithm, res.algorithm)}")
    for s in range(1, k + 1):
        exams = [graph.labels[v] for v in range(graph.n) if res.coloring[v] == s]
        when = f" [{cal[s - 1]}]" if cal else ""
        print(f"Slot {s}{when}: {', '.join(exams)}")
    print(f"Total slots used: {k}")
    status = "proven optimal" if res.optimal_proven else (
        "timed out (best found)" if res.timed_out else "not proven optimal")
    print(f"Status: {status}   Time: {res.time_ms:.2f} ms   Nodes: {res.nodes_expanded}")
    if a.output:
        write_schedule_csv(a.output, graph, res.coloring, cal)
        print(f"Schedule written to {a.output}")
    return 0


def cmd_compare(a) -> int:
    graph = load_graph(a.input, a.toronto)
    algos = a.algos.split(",") if a.algos else list(ALGORITHMS)
    print(f"Instance: {graph.name}  (n={graph.n}, |E|={graph.num_edges}, "
          f"density={graph.density:.3f})")
    head = ["Algorithm", "Slots", "Optimal?", "Time (ms)", "Nodes", "Backtracks/Pruned", "Timeout"]
    rows = []
    for name in algos:
        r = run_algorithm(name.strip(), graph, timeout=a.timeout, **_opts(a))
        if r.skipped:
            rows.append([LABELS[r.algorithm], "-", "-", "-", "-", "-", "skipped"])
            continue
        assert is_proper_coloring(graph, r.coloring), f"BUG: {name} returned a clash"
        bp = r.pruned if r.algorithm == "bnb" else r.backtracks
        opt = "yes" if r.optimal_proven else ("-" if r.algorithm.startswith("greedy") else "no")
        rows.append([LABELS[r.algorithm], str(r.slots), opt, f"{r.time_ms:.2f}",
                     str(r.nodes_expanded), str(bp), "yes" if r.timed_out else "no"])
    w = [max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(head)]
    line = " | ".join(h.ljust(w[i]) for i, h in enumerate(head))
    print(line)
    print("-+-".join("-" * x for x in w))
    for r in rows:
        print(" | ".join(c.ljust(w[i]) if i == 0 else c.rjust(w[i]) for i, c in enumerate(r)))
    return 0


def cmd_stats(a) -> int:
    graph = load_graph(a.input, a.toronto)
    st = graph.stats()
    for k in ["instance", "n", "edges", "density", "max_degree", "avg_degree", "students",
              "enrollments", "lb_clique"]:
        v = st[k]
        print(f"{k:12s}: {v:.4f}" if isinstance(v, float) else f"{k:12s}: {v}")
    print(f"{'clique':12s}: {', '.join(st['clique'])}")
    return 0


def build_parser():
    ap = argparse.ArgumentParser(description="Exam timetabling via graph coloring")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("solve", help="solve with one algorithm and print the schedule")
    _add_input(s)
    s.add_argument("--algo", choices=ALGORITHMS, default="bnb")
    s.add_argument("--timeout", type=float, default=60.0, help="seconds (default 60)")
    s.add_argument("--order", choices=["degree", "natural"], default=None,
                   help="vertex order for backtracking / B&B (default: degree)")
    s.add_argument("--greedy-order", help="first-fit greedy with a custom comma-separated order")
    s.add_argument("--max-n", type=int, default=None, help="brute force size limit (default 10)")
    s.add_argument("--output", help="write course_code,slot CSV")
    s.add_argument("--start-date", help="optional: map slots to dates from YYYY-MM-DD (skip weekends)")
    s.add_argument("--slot-times", default="08:00,13:00", help="slot times per day")
    s.set_defaults(func=cmd_solve)

    c = sub.add_parser("compare", help="run several algorithms and print a table")
    _add_input(c)
    c.add_argument("--timeout", type=float, default=60.0)
    c.add_argument("--algos", help=f"comma-separated subset of {','.join(ALGORITHMS)}")
    c.add_argument("--order", choices=["degree", "natural"], default=None)
    c.add_argument("--max-n", type=int, default=None)
    c.set_defaults(func=cmd_compare)

    t = sub.add_parser("stats", help="graph statistics and clique lower bound")
    _add_input(t)
    t.set_defaults(func=cmd_stats)
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
