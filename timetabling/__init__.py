"""Exam timetabling as graph coloring (Kelompok 8, DAA, Informatika UNS).

Vertices are exams, an edge joins two exams that share at least one student, and a color is a
time slot. A proper coloring with the fewest colors is a clash-free timetable with the fewest
slots (the chromatic number chi(G)).
"""

from .graph import ConflictGraph, greedy_clique, lower_bound, welsh_powell_order
from .metrics import Result
from .validate import count_slots, is_proper_coloring

ALGORITHMS = ("brute", "greedy", "greedy-natural", "backtracking", "bnb")


def run_algorithm(name, graph, timeout=60.0, **kwargs):
    """Dispatch by CLI name. Every algorithm returns a :class:`Result`."""
    from .backtracking import backtracking
    from .branch_and_bound import branch_and_bound
    from .brute_force import brute_force
    from .greedy import greedy_natural_order, welsh_powell

    if name == "brute":
        return brute_force(graph, timeout=timeout, **kwargs)
    if name == "greedy":
        return welsh_powell(graph, **kwargs)
    if name == "greedy-natural":
        return greedy_natural_order(graph, **kwargs)
    if name == "backtracking":
        return backtracking(graph, timeout=timeout, **kwargs)
    if name == "bnb":
        return branch_and_bound(graph, timeout=timeout, **kwargs)
    raise ValueError(f"unknown algorithm {name!r}; choose from {ALGORITHMS}")


__all__ = [
    "ALGORITHMS",
    "ConflictGraph",
    "Result",
    "count_slots",
    "greedy_clique",
    "is_proper_coloring",
    "lower_bound",
    "run_algorithm",
    "welsh_powell_order",
]
