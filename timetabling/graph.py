"""Conflict graph: vertices = exams, edge = at least one shared student.

Vertices are integers 0..n-1 in *input order* (first appearance in the enrollment CSV, or the
order of the Toronto ``.crs`` file). ``labels[i]`` is the exam/course code of vertex i.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Iterable, Sequence


@dataclass
class ConflictGraph:
    labels: list[str]
    adj: list[set[int]]
    weights: dict[tuple[int, int], int] = field(default_factory=dict)
    name: str = "graph"
    num_students: int = 0
    num_enrollments: int = 0

    # ----------------------------------------------------------------- construction
    @classmethod
    def from_groups(
        cls,
        groups: Iterable[Iterable[str]],
        labels: Sequence[str] | None = None,
        name: str = "graph",
    ) -> "ConflictGraph":
        """Build from one group (set of course codes) per student.

        ``labels`` fixes the vertex set and order (e.g. all courses of a ``.crs`` file, so exams
        nobody takes still appear as isolated vertices). Without it, vertices are created in order
        of first appearance. Duplicate codes inside one group are ignored, so every edge is stored
        once (deduplicated) and its weight counts distinct students.
        """
        index: dict[str, int] = {}
        order: list[str] = []
        if labels is not None:
            for lab in labels:
                if lab not in index:
                    index[lab] = len(order)
                    order.append(lab)
        weights: dict[tuple[int, int], int] = {}
        n_students = 0
        n_enroll = 0
        pending: list[list[int]] = []
        for group in groups:
            ids: list[int] = []
            seen: set[int] = set()
            for code in group:
                if code not in index:
                    index[code] = len(order)
                    order.append(code)
                v = index[code]
                if v not in seen:
                    seen.add(v)
                    ids.append(v)
            if not ids:
                continue
            n_students += 1
            n_enroll += len(ids)
            pending.append(ids)
        adj: list[set[int]] = [set() for _ in order]
        for ids in pending:
            for u, v in combinations(sorted(ids), 2):
                adj[u].add(v)
                adj[v].add(u)
                weights[(u, v)] = weights.get((u, v), 0) + 1
        return cls(order, adj, weights, name, n_students, n_enroll)

    @classmethod
    def from_edges(
        cls, n: int, edges: Iterable[tuple[int, int]], name: str = "graph", labels=None
    ) -> "ConflictGraph":
        labs = list(labels) if labels is not None else [str(i + 1) for i in range(n)]
        adj: list[set[int]] = [set() for _ in range(n)]
        weights: dict[tuple[int, int], int] = {}
        for u, v in edges:
            if u == v:
                continue
            a, b = min(u, v), max(u, v)
            adj[a].add(b)
            adj[b].add(a)
            weights[(a, b)] = 1
        return cls(labs, adj, weights, name)

    # ----------------------------------------------------------------- views
    @property
    def n(self) -> int:
        return len(self.labels)

    @property
    def num_edges(self) -> int:
        return sum(len(s) for s in self.adj) // 2

    @property
    def degrees(self) -> list[int]:
        return [len(s) for s in self.adj]

    @property
    def density(self) -> float:
        n = self.n
        return 0.0 if n < 2 else 2 * self.num_edges / (n * (n - 1))

    def edges(self) -> list[tuple[int, int]]:
        return [(u, v) for u in range(self.n) for v in self.adj[u] if u < v]

    def adjacency_matrix(self) -> list[list[bool]]:
        """Boolean matrix ``GRAF[i][j]`` as in the backtracking slide (0-based here)."""
        n = self.n
        mat = [[False] * n for _ in range(n)]
        for u in range(n):
            for v in self.adj[u]:
                mat[u][v] = True
        return mat

    def stats(self) -> dict:
        deg = self.degrees
        clique = greedy_clique(self)
        return {
            "instance": self.name,
            "n": self.n,
            "edges": self.num_edges,
            "density": self.density,
            "max_degree": max(deg) if deg else 0,
            "avg_degree": (sum(deg) / len(deg)) if deg else 0.0,
            "students": self.num_students,
            "enrollments": self.num_enrollments,
            "lb_clique": len(clique),
            "clique": [self.labels[v] for v in clique],
        }


def welsh_powell_order(graph: ConflictGraph) -> list[int]:
    """Largest degree first; ties broken by vertex index (input order) for determinism."""
    return sorted(range(graph.n), key=lambda v: (-len(graph.adj[v]), v))


def greedy_clique(graph: ConflictGraph, max_starts: int | None = None) -> list[int]:
    """Heuristic maximum clique, used as the lower bound LB <= chi(G).

    For each start vertex (all vertices by default, highest degree first) the clique grows by
    repeatedly adding the candidate that has the most neighbours among the remaining candidates
    (ties: higher degree, then lower index); candidates are always adjacent to every vertex chosen
    so far. The largest clique over all starts is returned.

    Any clique of size q needs q different colors, so q is a *valid* lower bound on chi(G). It is a
    heuristic clique, so the bound is not necessarily tight (the true maximum clique may be larger,
    and chi(G) may exceed the maximum clique size anyway).
    """
    n = graph.n
    if n == 0:
        return []
    adj = graph.adj
    starts = welsh_powell_order(graph)
    if max_starts is not None:
        starts = starts[:max_starts]
    best: list[int] = [starts[0]]
    for s in starts:
        if len(adj[s]) + 1 <= len(best):
            continue  # cannot beat the current best clique
        clique = [s]
        cand = set(adj[s])
        while cand:
            if len(clique) + len(cand) <= len(best):
                break
            v = max(cand, key=lambda x: (len(adj[x] & cand), len(adj[x]), -x))
            clique.append(v)
            cand &= adj[v]
        if len(clique) > len(best):
            best = clique
    return best


def lower_bound(graph: ConflictGraph) -> int:
    """LB = size of the heuristic clique (at least 1 for a non-empty graph)."""
    return len(greedy_clique(graph)) if graph.n else 0
