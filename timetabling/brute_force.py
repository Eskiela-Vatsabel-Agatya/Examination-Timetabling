"""Brute force (exhaustive search) for minimum-slot exam timetabling.

Course slides (``2. Algoritma Brute Force``): brute force is the *straightforward* approach based
directly on the problem statement ("just do it"). Here that means: for m = 1, 2, ... enumerate
every one of the m^n assignments of a slot to each exam and return the first one with no clash.
The first m that has a proper assignment is chi(G), so the answer is optimal.

Complexity: O(m^n * |E|) per value of m (each assignment is checked against every edge).
Only usable for tiny graphs, so it refuses graphs with n > ``max_n`` (default 10).
"""

from __future__ import annotations

from itertools import product

from .graph import ConflictGraph
from .greedy import welsh_powell
from .metrics import Deadline, base_result

CHECK_EVERY = 4096


def brute_force(graph: ConflictGraph, timeout: float | None = 60.0, max_n: int = 10, **_):
    res = base_result("brute", graph)
    n = graph.n
    if n > max_n:
        res.skipped = True
        res.note = f"skipped: n={n} > max_n={max_n}"
        return res
    deadline = Deadline(timeout)
    edges = graph.edges()
    checked = 0
    if n == 0:
        res.slots, res.coloring, res.optimal_proven = 0, [], True
        return res
    for m in range(1, n + 1):
        for assign in product(range(1, m + 1), repeat=n):
            checked += 1
            if checked % CHECK_EVERY == 0 and deadline.expired():
                fb = welsh_powell(graph)
                res.coloring, res.slots = fb.coloring, fb.slots
                res.timed_out = True
                res.lb = m  # every m' < m was exhausted without success
                res.nodes_expanded = checked
                res.time_ms = deadline.elapsed_ms()
                res.note = "timeout; reporting greedy fallback coloring"
                return res
            for u, v in edges:
                if assign[u] == assign[v]:
                    break
            else:
                res.coloring = list(assign)
                res.slots = len(set(assign))
                res.optimal_proven = True
                res.lb = res.slots
                res.nodes_expanded = checked
                res.time_ms = deadline.elapsed_ms()
                return res
    raise AssertionError("unreachable: n colors always suffice")
