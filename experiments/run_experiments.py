"""Run the full experiment suite and write results/*.csv.

    python experiments/run_experiments.py                 # everything (E0-E3), 4 workers
    python experiments/run_experiments.py --only e0,e2    # a subset
    python experiments/run_experiments.py --quick         # tiny smoke run into results_quick/

E0  correctness: toy data, 4-vertex path, brute force == backtracking == B&B on random small graphs
E1  scaling on synthetic data (two density settings, several seeds, timeout per run)
E2  Toronto/Carter benchmark
E3  greedy order sensitivity (random vertex orders vs Welsh-Powell vs optimum)

Each (graph, algorithm) pair is one task; tasks run in a process pool. Every coloring is checked
with ``is_proper_coloring`` inside the worker *before* its row is written; a failed check raises
and stops the whole run (it would be a bug).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from generator.generate_enrollment import course_codes, generate_enrollment, write_csv  # noqa: E402
from timetabling import is_proper_coloring, run_algorithm  # noqa: E402
from timetabling.graph import ConflictGraph, greedy_clique, lower_bound  # noqa: E402
from timetabling.greedy import first_fit, greedy_with_order  # noqa: E402
from timetabling.io import graph_from_rows, read_enrollment_csv, read_toronto  # noqa: E402
from timetabling.metrics import CSV_FIELDS  # noqa: E402

# ------------------------------------------------------------------ configuration
E1_SIZES = [10, 15, 20, 25, 30, 40, 50, 75, 100, 150, 200]
E1_SETTINGS = {  # name: (min courses per student, max courses per student)
    "default": (3, 6),
    "low": (2, 4),
}
STUDENTS_PER_COURSE = 5
E2_EXACT = ["hec-s-92", "sta-f-83", "yor-f-83", "ute-s-92", "ear-f-83", "tre-s-92"]
E2_GREEDY_ONLY = ["car-f-92", "car-s-91", "kfu-s-93", "lse-f-91", "rye-s-93", "uta-s-92"]
# Number of time slots ("Timeslots") listed for each instance on the benchmark page
# https://people.cs.nott.ac.uk/pszrq/data.htm (Qu et al., J. Scheduling 12(1), 2009). These are the
# periods of the standard uncapacitated problem, i.e. known feasible slot counts, NOT proven
# chromatic numbers. For sta-f-83 the page lists 13 (versions I/II).
E2_QU_TIMESLOTS = {
    "car-s-91": 35, "car-f-92": 32, "ear-f-83": 24, "hec-s-92": 18, "kfu-s-93": 20,
    "lse-f-91": 18, "rye-s-93": 23, "sta-f-83": 13, "tre-s-92": 23, "uta-s-92": 35,
    "ute-s-92": 10, "yor-f-83": 21,
}
EXACT = ["backtracking", "bnb"]
GREEDY = ["greedy", "greedy-natural"]

EXTRA_FIELDS = ["experiment", "setting", "seed", "students", "enrollments", "max_degree",
                "lb_clique"]
ROW_FIELDS = EXTRA_FIELDS + CSV_FIELDS


# ------------------------------------------------------------------ graph builders
def synthetic_graph(setting: str, n: int, seed: int, write_dir: str | None = None):
    lo, hi = E1_SETTINGS[setting]
    rows = generate_enrollment(n, STUDENTS_PER_COURSE * n, lo, hi, seed)
    name = f"syn-{setting}-n{n}-s{seed}"
    if write_dir:
        path = os.path.join(write_dir, name + ".csv")
        if not os.path.exists(path):
            write_csv(rows, path, {"courses": n, "students": STUDENTS_PER_COURSE * n,
                                   "min_per_student": lo, "max_per_student": hi,
                                   "seed": seed, "skew": 0.0, "setting": setting})
    return graph_from_rows(rows, name=name, labels=course_codes(n))


def e1_seed(n: int, s: int) -> int:
    return 100 * n + s


def random_small_graph(n: int, p: float, seed: int) -> ConflictGraph:
    rng = random.Random(seed)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < p]
    return ConflictGraph.from_edges(n, edges, name=f"rand-n{n}-p{p}-s{seed}")


def build_graph(spec: dict) -> ConflictGraph:
    kind = spec["kind"]
    if kind == "csv":
        return read_enrollment_csv(os.path.join(ROOT, spec["path"]))
    if kind == "toronto":
        return read_toronto(os.path.join(ROOT, "data", "toronto", spec["name"]))
    if kind == "synthetic":
        return synthetic_graph(spec["setting"], spec["n"], spec["seed"])
    if kind == "random":
        return random_small_graph(spec["n"], spec["p"], spec["seed"])
    raise ValueError(kind)


# ------------------------------------------------------------------ worker
def run_task(task: dict) -> dict:
    g = build_graph(task["graph"])
    algo = task["algo"]
    if algo == "greedy-custom":
        idx = {lab: i for i, lab in enumerate(g.labels)}
        res = greedy_with_order(g, [idx[x] for x in task["order"]], name="greedy-custom")
    else:
        res = run_algorithm(algo, g, timeout=task["timeout"], **task.get("opts", {}))
    if not res.skipped:
        if not is_proper_coloring(g, res.coloring):
            raise AssertionError(f"INVALID COLORING: {algo} on {g.name}")
        if res.slots != len(set(res.coloring)):
            raise AssertionError(f"slot count mismatch: {algo} on {g.name}")
    row = res.row()
    row.update({
        "experiment": task["experiment"],
        "setting": task.get("setting", ""),
        "seed": task.get("seed", ""),
        "students": g.num_students,
        "enrollments": g.num_enrollments,
        "max_degree": max(g.degrees) if g.n else 0,
        "lb_clique": lower_bound(g),
    })
    out = {"row": row}
    if task.get("keep_coloring") and res.coloring is not None:
        out["coloring"] = {g.labels[v]: c for v, c in enumerate(res.coloring)}
    return out


def run_pool(tasks, workers, out_csv, label, keep=None):
    """Run tasks, write rows incrementally (so partial results survive), return rows."""
    rows = []
    t0 = time.perf_counter()
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ROW_FIELDS)
        w.writeheader()
        if workers <= 1:
            it = (run_task(t) for t in tasks)
            futures = None
        else:
            ex = ProcessPoolExecutor(max_workers=workers)
            futures = [ex.submit(run_task, t) for t in tasks]
            it = (f.result() for f in as_completed(futures))
        try:
            for i, out in enumerate(it, 1):
                r = out["row"]
                rows.append(r)
                w.writerow(r)
                fh.flush()
                if keep is not None and "coloring" in out:
                    keep[(r["instance"], r["algorithm"])] = out["coloring"]
                print(f"[{label} {i}/{len(tasks)} {time.perf_counter() - t0:7.1f}s] "
                      f"{r['instance']:24s} {r['algorithm']:14s} slots={r['slots']} "
                      f"opt={r['optimal_proven']} to={r['timed_out']} {r['time_ms']:.0f}ms",
                      flush=True)
        finally:
            if futures is not None:
                ex.shutdown(cancel_futures=True)
    return rows


def sort_rows(rows, keys):
    rows.sort(key=lambda r: tuple(r[k] for k in keys))
    return rows


def rewrite(out_csv, rows):
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ROW_FIELDS)
        w.writeheader()
        w.writerows(rows)


# ------------------------------------------------------------------ E0
def e0(args, outdir):
    tasks = []
    algos = ["brute"] + GREEDY + EXACT
    for path in ["data/sample/toy.csv", "data/sample/path4.csv"]:
        for a in algos:
            tasks.append({"experiment": "E0", "graph": {"kind": "csv", "path": path},
                          "algo": a, "timeout": args.timeout})
    tasks.append({"experiment": "E0", "graph": {"kind": "csv", "path": "data/sample/path4.csv"},
                  "algo": "greedy-custom", "order": ["1", "4", "2", "3"], "timeout": 0,
                  "setting": "order=1,4,2,3"})
    k = 0
    for n in range(4, 10):
        for p in (0.3, 0.5, 0.7):
            for s in range(2 if not args.quick else 1):
                k += 1
                for a in algos:
                    tasks.append({"experiment": "E0", "seed": k,
                                  "graph": {"kind": "random", "n": n, "p": p, "seed": k},
                                  "algo": a, "timeout": args.timeout})
    rows = run_pool(tasks, args.workers, os.path.join(outdir, "e0_correctness.csv"), "E0")
    sort_rows(rows, ["instance", "algorithm"])
    rewrite(os.path.join(outdir, "e0_correctness.csv"), rows)
    # agreement check (brute == backtracking == bnb; greedy >= exact; LB <= exact)
    by = {}
    for r in rows:
        by.setdefault(r["instance"], {})[r["algorithm"]] = r
    bad = []
    for inst, d in by.items():
        ex = {a: d[a]["slots"] for a in ("brute", "backtracking", "bnb") if a in d
              and not d[a]["skipped"] and d[a]["optimal_proven"]}
        if len(set(ex.values())) > 1:
            bad.append((inst, ex))
        opt = next(iter(ex.values()), None)
        if opt is not None:
            for a in GREEDY:
                if a in d and d[a]["slots"] < opt:
                    bad.append((inst, "greedy below optimum"))
            if d["bnb"]["lb_clique"] > opt:
                bad.append((inst, "LB above optimum"))
    if bad:
        raise AssertionError(f"E0 disagreement: {bad}")
    print(f"E0: {len(by)} graphs, all exact methods agree", flush=True)
    return rows


# ------------------------------------------------------------------ E1
def e1(args, outdir):
    syn_dir = os.path.join(ROOT, "data", "synthetic")
    os.makedirs(syn_dir, exist_ok=True)
    tasks = []
    sizes = args.sizes
    for setting in args.settings:
        for n in sizes:
            for s in range(1, args.seeds + 1):
                seed = e1_seed(n, s)
                synthetic_graph(setting, n, seed, write_dir=syn_dir)
                algos = GREEDY + EXACT + (["brute"] if n <= 10 else [])
                for a in algos:
                    tasks.append({"experiment": "E1", "setting": setting, "seed": seed,
                                  "graph": {"kind": "synthetic", "setting": setting, "n": n,
                                            "seed": seed},
                                  "algo": a, "timeout": args.timeout})
    # expensive tasks first for better load balancing
    tasks.sort(key=lambda t: (t["algo"] in GREEDY, -t["graph"]["n"]))
    out = os.path.join(outdir, "e1_synthetic.csv")
    rows = run_pool(tasks, args.workers, out, "E1")
    sort_rows(rows, ["setting", "n", "seed", "algorithm"])
    rewrite(out, rows)
    aggregate_e1(rows, os.path.join(outdir, "e1_synthetic_agg.csv"))
    return rows


def _truthy(v):
    return v is True or v == "True"


def aggregate_e1(rows, path):
    # optimum per instance: slots of any exact run that proved optimality
    opt = {}
    for r in rows:
        if r["algorithm"] in ("brute", "backtracking", "bnb") and _truthy(r["optimal_proven"]) \
                and not _truthy(r["skipped"]):
            opt[r["instance"]] = int(r["slots"])
    groups = {}
    for r in rows:
        groups.setdefault((r["setting"], int(r["n"]), r["algorithm"]), []).append(r)
    fields = ["setting", "n", "algorithm", "runs", "skipped", "mean_density", "mean_lb",
              "mean_slots", "std_slots", "mean_time_ms", "std_time_ms", "median_time_ms",
              "max_time_ms", "mean_nodes", "std_nodes", "mean_backtracks", "mean_pruned",
              "optimal_proven", "timed_out", "known_optimum", "equals_optimum", "mean_gap_slots",
              "mean_gap_pct"]
    out = []
    for (setting, n, algo), rs in sorted(groups.items()):
        ran = [r for r in rs if not _truthy(r["skipped"])]
        f = lambda k: [float(r[k]) for r in ran]  # noqa: E731
        sd = lambda xs: statistics.stdev(xs) if len(xs) > 1 else 0.0  # noqa: E731
        known = [r for r in ran if r["instance"] in opt]
        eq = sum(1 for r in known if int(r["slots"]) == opt[r["instance"]])
        gaps = [int(r["slots"]) - opt[r["instance"]] for r in known]
        gpct = [100.0 * (int(r["slots"]) - opt[r["instance"]]) / opt[r["instance"]] for r in known]
        rec = {"setting": setting, "n": n, "algorithm": algo, "runs": len(ran),
               "skipped": len(rs) - len(ran)}
        if ran:
            rec.update({
                "mean_density": round(statistics.mean(f("density")), 4),
                "mean_lb": round(statistics.mean(f("lb_clique")), 2),
                "mean_slots": round(statistics.mean(f("slots")), 2),
                "std_slots": round(sd(f("slots")), 2),
                "mean_time_ms": round(statistics.mean(f("time_ms")), 3),
                "std_time_ms": round(sd(f("time_ms")), 3),
                "median_time_ms": round(statistics.median(f("time_ms")), 3),
                "max_time_ms": round(max(f("time_ms")), 3),
                "mean_nodes": round(statistics.mean(f("nodes_expanded")), 1),
                "std_nodes": round(sd(f("nodes_expanded")), 1),
                "mean_backtracks": round(statistics.mean(f("backtracks")), 1),
                "mean_pruned": round(statistics.mean(f("pruned")), 1),
                "optimal_proven": sum(1 for r in ran if _truthy(r["optimal_proven"])),
                "timed_out": sum(1 for r in ran if _truthy(r["timed_out"])),
                "known_optimum": len(known),
                "equals_optimum": eq,
                "mean_gap_slots": round(statistics.mean(gaps), 3) if gaps else "",
                "mean_gap_pct": round(statistics.mean(gpct), 2) if gpct else "",
            })
        out.append(rec)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    return out


# ------------------------------------------------------------------ E2
def e2(args, outdir):
    tasks = []
    for inst in E2_EXACT:
        for a in GREEDY + EXACT:
            tasks.append({"experiment": "E2", "setting": "exact", "keep_coloring": True,
                          "graph": {"kind": "toronto", "name": inst}, "algo": a,
                          "timeout": args.toronto_timeout})
    for inst in E2_GREEDY_ONLY:
        for a in GREEDY:
            tasks.append({"experiment": "E2", "setting": "greedy-only", "keep_coloring": True,
                          "graph": {"kind": "toronto", "name": inst}, "algo": a,
                          "timeout": args.toronto_timeout})
    tasks.sort(key=lambda t: t["algo"] in GREEDY)
    keep = {}
    raw = os.path.join(outdir, "e2_toronto_runs.csv")
    rows = run_pool(tasks, args.workers, raw, "E2", keep=keep)
    sort_rows(rows, ["instance", "algorithm"])
    rewrite(raw, rows)
    cdir = os.path.join(outdir, "e2_colorings")
    os.makedirs(cdir, exist_ok=True)
    for (inst, algo), col in keep.items():
        with open(os.path.join(cdir, f"{inst}__{algo}.json"), "w", encoding="utf-8") as fh:
            json.dump(col, fh)
    # wide summary table, one row per instance
    by = {}
    for r in rows:
        by.setdefault(r["instance"], {})[r["algorithm"]] = r
    fields = ["instance", "group", "n", "edges", "density", "students", "enrollments",
              "max_degree", "lb", "greedy_slots", "greedy_ms", "greedy_natural_slots",
              "greedy_natural_ms", "bt_slots", "bt_proven", "bt_timed_out", "bt_ms", "bt_nodes",
              "bt_backtracks", "bt_lb_final", "bnb_slots", "bnb_proven", "bnb_timed_out", "bnb_ms",
              "bnb_nodes", "bnb_pruned", "bnb_lb_final", "bnb_note", "greedy_proven_by_lb",
              "qu_timeslots", "qu_timeslots_source"]
    out = []
    for inst in E2_EXACT + E2_GREEDY_ONLY:
        d = by.get(inst)
        if not d:
            continue
        g = d["greedy"]
        rec = {"instance": inst, "group": g["setting"], "n": g["n"], "edges": g["edges"],
               "density": g["density"], "students": g["students"],
               "enrollments": g["enrollments"], "max_degree": g["max_degree"],
               "lb": g["lb_clique"], "greedy_slots": g["slots"], "greedy_ms": g["time_ms"],
               "greedy_natural_slots": d["greedy-natural"]["slots"],
               "greedy_natural_ms": d["greedy-natural"]["time_ms"],
               "greedy_proven_by_lb": int(g["slots"]) == int(g["lb_clique"]),
               "qu_timeslots": E2_QU_TIMESLOTS.get(inst, ""),
               "qu_timeslots_source": "https://people.cs.nott.ac.uk/pszrq/data.htm"}
        if "backtracking" in d:
            b = d["backtracking"]
            rec.update({"bt_slots": b["slots"], "bt_proven": b["optimal_proven"],
                        "bt_timed_out": b["timed_out"], "bt_ms": b["time_ms"],
                        "bt_nodes": b["nodes_expanded"], "bt_backtracks": b["backtracks"],
                        "bt_lb_final": b["lb"]})
        if "bnb" in d:
            b = d["bnb"]
            rec.update({"bnb_slots": b["slots"], "bnb_proven": b["optimal_proven"],
                        "bnb_timed_out": b["timed_out"], "bnb_ms": b["time_ms"],
                        "bnb_nodes": b["nodes_expanded"], "bnb_pruned": b["pruned"],
                        "bnb_lb_final": b["lb"], "bnb_note": b["note"]})
        out.append(rec)
    with open(os.path.join(outdir, "e2_toronto.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    return rows


# ------------------------------------------------------------------ E3
def e3(args, outdir):
    """Greedy with 100 random vertex orders on synthetic n=50 (seed 1 of each setting)."""
    n, s = 50, 1
    fields = ["setting", "instance", "n", "density", "trial", "order_kind", "slots"]
    ref_fields = ["setting", "instance", "welsh_powell", "natural", "random_min", "random_mean",
                  "random_max", "optimum", "optimum_proven", "optimum_ms", "lb"]
    rows, refs = [], []
    for setting in args.settings:
        g = synthetic_graph(setting, n, e1_seed(n, s))
        rng = random.Random(2026)
        for t in range(args.e3_orders):
            order = list(range(g.n))
            rng.shuffle(order)
            rows.append({"setting": setting, "instance": g.name, "n": g.n,
                         "density": round(g.density, 4), "trial": t + 1, "order_kind": "random",
                         "slots": max(first_fit(g, order))})
        wp = run_algorithm("greedy", g)
        nat = run_algorithm("greedy-natural", g)
        best = run_algorithm("bnb", g, timeout=args.toronto_timeout)
        assert is_proper_coloring(g, best.coloring)
        rs = [r["slots"] for r in rows if r["setting"] == setting]
        refs.append({"setting": setting, "instance": g.name, "welsh_powell": wp.slots,
                     "natural": nat.slots, "random_min": min(rs),
                     "random_mean": round(statistics.mean(rs), 2), "random_max": max(rs),
                     "optimum": best.slots, "optimum_proven": best.optimal_proven,
                     "optimum_ms": round(best.time_ms, 1), "lb": lower_bound(g)})
        print(f"E3 {setting}: WP={wp.slots} natural={nat.slots} random {min(rs)}..{max(rs)} "
              f"opt={best.slots} proven={best.optimal_proven}", flush=True)
    with open(os.path.join(outdir, "e3_greedy_orders.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(outdir, "e3_greedy_orders_ref.csv"), "w", newline="",
              encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ref_fields)
        w.writeheader()
        w.writerows(refs)


# ------------------------------------------------------------------ environment
def _ram_gb():
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.ullTotalPhys / 2 ** 30, 1)
    except Exception:
        return "unknown"


def _cpu_name():
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_Processor).Name"],
                capture_output=True, text=True, timeout=30).stdout.strip()
            if out:
                return out
        except Exception:
            pass
    return platform.processor() or "unknown"


def write_environment(args, outdir, started, extra=""):
    import matplotlib  # noqa: F401  (version only)
    lines = [
        f"date            : {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(started))}",
        f"cpu             : {_cpu_name()}",
        f"logical cpus    : {os.cpu_count()}",
        f"ram (GB)        : {_ram_gb()}",
        f"os              : {platform.platform()}",
        f"python          : {sys.version.split()[0]} ({platform.python_implementation()})",
        f"matplotlib      : {sys.modules['matplotlib'].__version__}",
        f"worker processes: {args.workers} (each run is single-threaded; runs execute in parallel)",
        f"E1 sizes        : {args.sizes}",
        f"E1 settings     : { {k: E1_SETTINGS[k] for k in args.settings} } courses per student, "
        f"students = {STUDENTS_PER_COURSE} x n",
        f"E1 seeds        : {args.seeds} per (setting, n); seed = 100*n + s, s = 1..{args.seeds}",
        f"timeout E0/E1   : {args.timeout} s per run",
        f"timeout E2/E3   : {args.toronto_timeout} s per exact run",
        f"B&B max live    : 2,000,000 nodes",
        f"brute force     : only n <= 10",
    ]
    with open(os.path.join(outdir, "environment.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n" + extra)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--only", default="e0,e1,e2,e3")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--toronto-timeout", type=float, default=300.0)
    ap.add_argument("--sizes", default=",".join(map(str, E1_SIZES)))
    ap.add_argument("--settings", default="default,low")
    ap.add_argument("--e3-orders", type=int, default=100)
    ap.add_argument("--quick", action="store_true", help="tiny smoke run into results_quick/")
    ap.add_argument("--outdir", default=None)
    args = ap.parse_args(argv)
    args.sizes = [int(x) for x in args.sizes.split(",")]
    args.settings = [s.strip() for s in args.settings.split(",")]
    if args.quick:
        args.sizes, args.seeds, args.timeout, args.toronto_timeout = [10, 20, 30], 2, 2.0, 3.0
        args.e3_orders = 10
    outdir = args.outdir or os.path.join(ROOT, "results_quick" if args.quick else "results")
    os.makedirs(outdir, exist_ok=True)
    started = time.time()
    t0 = time.perf_counter()
    timings = {}
    only = [x.strip() for x in args.only.split(",")]
    for name, fn in (("e0", e0), ("e1", e1), ("e2", e2), ("e3", e3)):
        if name in only:
            t = time.perf_counter()
            fn(args, outdir)
            timings[name] = time.perf_counter() - t
            print(f"== {name} done in {timings[name]:.1f} s", flush=True)
    total = time.perf_counter() - t0
    log = "".join(f"wall time {k}      : {v:.1f} s ({v / 60:.1f} min)\n" for k, v in timings.items())
    log += f"wall time total   : {total:.1f} s ({total / 60:.1f} min)\n"
    prev = os.path.join(outdir, "run_log.txt")
    with open(prev, "a", encoding="utf-8") as fh:
        fh.write(f"--- run started {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(started))}"
                 f"  --only {args.only}\n{log}")
    write_environment(args, outdir, started, extra=log)
    print(log)


if __name__ == "__main__":
    main()
