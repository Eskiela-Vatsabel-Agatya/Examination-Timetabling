## 7. Interpretation for the paper (qualitative; numbers are in the tables above)

1. **Greedy is fast but not reliably optimal.** Welsh-Powell needs at most a few milliseconds even
   for the largest instances (at most 1.37 ms on synthetic data and 7.01 ms on Toronto; raw
   `time_ms` in `e1_synthetic.csv` and `e2_toronto_runs.csv`). It matches the proven optimum on the small,
   very dense synthetic graphs, but less and less often as n grows (`fig_gap_greedy.png`). The
   natural input order is never better than Welsh-Powell on average and is clearly worse on most
   Toronto instances. E3 shows the order sensitivity directly: none of 100 random orders reached
   the optimum on either n = 50 instance (`fig_greedy_orders.png`).
2. **Backtracking (slide procedure) hits the exponential wall first.** It is exact and finishes
   instantly when LB = UB, but as soon as it has to prove that UB - 1 colors are impossible, the
   m-ary tree without symmetry breaking explodes. It first times out at n = 40 (standard) and
   n = 25 (low density) (`fig_runtime_vs_n.png`).
3. **Least-cost B&B proves optimality on larger instances, then runs out of memory.** B&B proved
   the optimum for every seed up to n = 50 in both settings, including all instances where
   greedy was not optimal. From n = 75 every B&B run stopped on the 2,000,000 live-node guard
   after 14.5-23.0 s (`time_ms` of those rows), not on the 60 s time limit. This is the characteristic cost of
   least-cost (BFS-like) search: all live nodes with a larger c^ wait in Q while the cheapest
   level is exhausted, so memory, not time, becomes the binding constraint. Backtracking (DFS)
   needs only O(n) memory but explores far more nodes. The plateau of the B&B line at n >= 75 in
   `fig_runtime_vs_n.png` and `fig_nodes_vs_n.png` is this memory stop (annotated in the figures)
   and must not be read as "B&B is faster there".
4. **Unfinished exact runs never improved on greedy** (computed finding in section 6). For large
   instances the practical answer is greedy + the clique lower bound; the exact methods are useful
   to *certify* optimality when the instance is small or when LB = UB.
5. **Toronto/Carter.**
   * sta-f-83: greedy = clique LB = 13, so 13 slots are proven optimal with no search.
   * hec-s-92: both exact methods proved 17 slots, 3 fewer than greedy Welsh-Powell (20) and 1
     fewer than the 18 time slots listed on the benchmark page (that column is the number of
     periods used for the standard uncapacitated problem, not a chromatic number).
   * yor-f-83, ute-s-92, ear-f-83, tre-s-92: neither exact method closed the gap between LB and
     greedy within 300 s / the memory guard. For ute-s-92 the benchmark page lists 10 time slots,
     which equals our clique LB of 10; taken together this implies chi(ute-s-92) = 10, which our
     methods did not reach (greedy and the exact runs stayed at 11). This last statement combines
     our LB with the page's value and should be worded as such.
   * The six larger instances were run with the greedy methods and LB only, as planned.

## 8. Known limitations (state these in the paper)

- **Heuristic lower bound.** LB is the size of a clique found greedily. It is always valid but
  not necessarily tight; B&B and backtracking start from it, and a weak LB makes the search
  harder (LB falls well below the slot counts for large sparse graphs, `fig_slots_vs_n.png`).
- **Limits on the exact methods.** 60 s per run on synthetic data, 300 s per exact run on
  Toronto, and 2,000,000 live nodes for B&B. Unfinished runs report the best known solution
  (always the greedy result here) with `optimal_proven = False`.
- **Symmetry breaking only in B&B.** The B&B design (as specified for this project) lets a node
  open at most one new slot; the backtracking implementation follows the course slide procedure
  `PewarnaanGraf`/`WarnaBerikutnya`, which has no symmetry breaking. The node and time gap between
  the two therefore comes from both least-cost ordering *and* symmetry breaking; the two effects
  were not measured separately (possible future work: backtracking with the same symmetry rule).
- **Synthetic data.** Enrollments are generated, not real UNS data. With students = 5n the small
  graphs are almost complete (density about 1 at n = 10), so many small instances are trivial
  (greedy = LB). The low-density setting was added to cover sparser graphs.
- **Brute force** was only run for n <= 10. On the E1 graphs with n = 10 (chi = 9 or 10) it timed
  out in every run because it enumerates m^10 assignments for every m below chi; its correctness
  role is covered by E0 (36 random graphs with n <= 9).
- **Single machine, Python.** All timings are from one laptop (see environment) with 4 worker
  processes running in parallel, each run single-threaded. Absolute times are implementation- and
  machine-specific; compare trends, not exact milliseconds. During the first minutes of E1 a short
  (about 30 s) smoke test and a headless-browser screenshot ran on the same machine; with 16
  logical CPUs this is unlikely to matter, but it is noted for completeness.
- **Benchmark version.** Version I (original) of the Toronto data. Our counts match the benchmark
  page except ute-s-92, where we count 2,749 students instead of 2,750 (the `.stu` file contains
  one empty line, which we skip), and rye-s-93, where the file has 486 exams while the page lists
  482. pur-s-93 (2,419 exams) was not used.

## 9. Deviations from the Phase 1 plan

- Nothing was cut for time: all 11 sizes, 5 seeds, both density settings, the 300 s Toronto limit
  and the optional E3 were run. Total wall time 32.1 min (environment section).
- A second density setting (`low`, 2-4 courses per student) was added, as the plan allowed.
- E2 also stores every coloring (`results/e2_colorings/*.json`) so any Toronto result can be
  re-validated.

## 10. Files produced

| File | Content |
|---|---|
| `results/e0_correctness.csv` | E0: one row per (graph, algorithm): toy, path4 (incl. greedy order 1,4,2,3), 36 random small graphs |
| `results/e1_synthetic.csv` | E1 raw: one row per (setting, n, seed, algorithm), 450 rows |
| `results/e1_synthetic_agg.csv` | E1 aggregated per (setting, n, algorithm): mean/std/median/max time, slots, nodes, counts of proven/timed-out runs, greedy-vs-optimum counts and gaps |
| `results/e2_toronto_runs.csv` | E2 raw: one row per (instance, algorithm) |
| `results/e2_toronto.csv` | E2 wide table per instance (statistics, LB, all algorithms, benchmark-page time slots with source URL) |
| `results/e2_colorings/` | E2 colorings as JSON (exam id -> slot) |
| `results/e3_greedy_orders.csv` | E3: slots of greedy for 100 random orders per setting |
| `results/e3_greedy_orders_ref.csv` | E3 reference values: LB, optimum (B&B), Welsh-Powell, natural, random min/mean/max |
| `results/environment.txt` | machine, Python, parameters, wall times |
| `results/run_log.txt` | appended log of experiment runs |
| `results/RESULTS_SUMMARY.md` | this file |
| `figures/fig_runtime_vs_n.png` | runtime (log) vs n per algorithm, both density settings, timeout and memory stop marked |
| `figures/fig_slots_vs_n.png` | mean slots vs n per algorithm with the clique lower bound |
| `figures/fig_nodes_vs_n.png` | nodes expanded (log), backtracking vs B&B |
| `figures/fig_gap_greedy.png` | % of instances (with proven optimum) where greedy equals the optimum |
| `figures/fig_toy_graph.png` | 5-course conflict graph colored with the optimal 3-slot schedule |
| `figures/fig_toronto_bar.png` | slots per Toronto instance per algorithm, LB and benchmark-page slots |
| `figures/fig_flowchart.png`, `figures/fig_flowchart.mmd` | research flow (PNG + Mermaid source) |
| `figures/fig_greedy_orders.png` | E3 distribution of greedy slots over random orders |
