"""Greedy graph coloring (first-fit) for exam timetabling.

Course slides (``3. Algoritma Greedy``): a greedy algorithm builds the solution step by step; at
each step it takes the best choice available *now* (local optimum, "take what you can get now!")
without looking ahead, hoping to end at the global optimum. There is no guarantee that it does.

Mapping to the slide's elements:
* himpunan kandidat C  : the exams not yet scheduled
* fungsi seleksi       : the next exam in a fixed order (Welsh-Powell: largest degree first)
* fungsi kelayakan     : a slot is feasible for an exam if no already-scheduled neighbour uses it
* fungsi obyektif      : number of slots (to minimise)
* choice at each step  : the smallest feasible slot (first-fit); decisions are never undone

Welsh & Powell (1967) proposed ordering the vertices by non-increasing degree. Greedy coloring
itself is not in the course slides and is cited externally.

Complexity: O(n log n) for sorting + O(n + |E|) for first-fit with adjacency sets
(O(n^2) with an adjacency matrix).
"""

from __future__ import annotations

from typing import Sequence

from .graph import ConflictGraph, welsh_powell_order
from .metrics import Deadline, base_result


def first_fit(graph: ConflictGraph, order: Sequence[int]) -> list[int]:
    """Color vertices in ``order``; each gets the smallest slot unused by colored neighbours."""
    color = [0] * graph.n
    adj = graph.adj
    for v in order:
        used = {color[u] for u in adj[v]}
        c = 1
        while c in used:
            c += 1
        color[v] = c
    return color


def greedy_with_order(graph: ConflictGraph, order: Sequence[int], name: str = "greedy-custom"):
    if sorted(order) != list(range(graph.n)):
        raise ValueError("order must be a permutation of all vertices")
    t = Deadline(None)
    coloring = first_fit(graph, order)
    res = base_result(name, graph)
    res.time_ms = t.elapsed_ms()
    res.coloring = coloring
    res.slots = max(coloring) if coloring else 0
    res.nodes_expanded = graph.n
    res.note = "heuristic; optimality not checked"
    return res


def welsh_powell(graph: ConflictGraph, **_):
    """Greedy, Welsh-Powell order (degree descending, ties by input order)."""
    t = Deadline(None)
    order = welsh_powell_order(graph)
    coloring = first_fit(graph, order)
    res = base_result("greedy", graph)
    res.time_ms = t.elapsed_ms()
    res.coloring = coloring
    res.slots = max(coloring) if coloring else 0
    res.nodes_expanded = graph.n
    res.note = "heuristic; optimality not checked"
    return res


def greedy_natural_order(graph: ConflictGraph, **_):
    """Greedy, natural (input) order: same first-fit rule, vertices 0..n-1."""
    t = Deadline(None)
    coloring = first_fit(graph, range(graph.n))
    res = base_result("greedy-natural", graph)
    res.time_ms = t.elapsed_ms()
    res.coloring = coloring
    res.slots = max(coloring) if coloring else 0
    res.nodes_expanded = graph.n
    res.note = "heuristic; optimality not checked"
    return res
