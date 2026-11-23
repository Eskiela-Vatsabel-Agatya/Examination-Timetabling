"""Checks that a coloring is a valid (clash-free) timetable."""

from __future__ import annotations

from typing import Sequence

from .graph import ConflictGraph


def is_proper_coloring(graph: ConflictGraph, coloring: Sequence[int]) -> bool:
    """True iff every vertex has a color >= 1 and no edge joins two vertices of the same color.

    ``coloring[v]`` is the slot (1-based) of vertex v.
    """
    if coloring is None or len(coloring) != graph.n:
        return False
    if any((c is None) or (c < 1) for c in coloring):
        return False
    for u in range(graph.n):
        cu = coloring[u]
        for v in graph.adj[u]:
            if coloring[v] == cu:
                return False
    return True


def count_slots(coloring: Sequence[int]) -> int:
    """Number of distinct slots used."""
    return len(set(coloring)) if coloring else 0


def clashes(graph: ConflictGraph, coloring: Sequence[int]) -> list[tuple[str, str]]:
    """List of clashing exam pairs (empty for a proper coloring)."""
    out = []
    for u, v in graph.edges():
        if coloring[u] == coloring[v]:
            out.append((graph.labels[u], graph.labels[v]))
    return out
