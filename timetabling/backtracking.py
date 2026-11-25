"""Backtracking (runut-balik) for minimum-slot exam timetabling.

This mirrors the course slide procedures ``PewarnaanGraf(k)`` and ``WarnaBerikutnya(k)``
(``7. Algoritma Runut Balik``, graph coloring section), which solve the *m-coloring decision
problem*: can the graph be colored with colors {1..m} so that no two adjacent vertices share a
color?

Slide pseudocode (rewritten 1:1 below, 0-based indices):

    procedure PewarnaanGraf(input k)            procedure WarnaBerikutnya(input k)
      stop <- false                               stop <- false
      while not stop do                           while not stop do
        WarnaBerikutnya(k)                          x[k] <- (x[k]+1) mod (m+1)
        if x[k] = 0 then stop <- true               if x[k] = 0 then stop <- true
        else                                        else
          if k = n then CetakSolusi(X,n)              j <- 1; keluar <- false
          else PewarnaanGraf(k+1)                     while (j<=n) and not keluar do
                                                        if GRAF[k,j] and x[k]=x[j] then keluar<-true
                                                        else j <- j+1
                                                      if j = n+1 then stop <- true

Deviations from the slides (all deliberate, documented):

1. **Stop at the first solution.** The slide prints *all* solutions (``CetakSolusi``); we only
   need one, so ``pewarnaan_graf`` returns True as soon as k = n is colored.
2. **Neighbour scan.** ``WarnaBerikutnya`` scans the whole row ``GRAF[k,1..n]``; we scan only the
   true entries of that row (the adjacency list of k). The result is identical, because a false
   entry never causes a clash, but it costs O(deg k) instead of O(n).
3. **Vertex order.** The slide colors vertices 1..n. We color them in Welsh-Powell order
   (largest degree first), the same order used by greedy and branch and bound, so the comparison
   is fair. ``order="natural"`` gives the slide's input order.
4. **Minimum number of colors.** The slide solves the decision version for a given m. To find the
   minimum we run it for m = LB, LB+1, ..., UB-1, where LB is the clique lower bound and UB is the
   Welsh-Powell result. The first m that succeeds is chi(G) (every smaller m was proven
   impossible). If none succeeds, the greedy coloring with UB colors is optimal.
5. **Timeout.** A wall-clock deadline is polled every 1024 nodes; on timeout the best coloring
   known so far (the greedy one) is returned with ``optimal_proven=False``.

Counters: ``nodes_expanded`` = valid color assignments x[k] (nodes of the dynamic state-space tree
that pass the bounding function), ``color_checks`` = colors tried by WarnaBerikutnya,
``backtracks`` = times WarnaBerikutnya runs out of colors (x[k] = 0) and the search returns to
vertex k-1.

Complexity (slides): the state-space tree is an m-ary tree of height n+1, each internal node costs
O(mn) in WarnaBerikutnya, so the worst case is O(n * m^n).
"""

from __future__ import annotations

import sys

from .graph import ConflictGraph, lower_bound, welsh_powell_order
from .greedy import welsh_powell
from .metrics import Deadline, SearchTimeout, base_result

CHECK_MASK = 1023  # poll the clock every 1024 nodes


class _MColoring:
    """State for the decision version with a fixed number of colors m."""

    def __init__(self, nbr: list[list[int]], m: int, deadline: Deadline):
        self.nbr = nbr  # nbr[k] = positions j with GRAF[k, j] = true
        self.n = len(nbr)
        self.m = m
        self.x = [0] * self.n  # x[k] = color of the k-th vertex in the order (0 = none)
        self.deadline = deadline
        self.nodes = 0
        self.checks = 0
        self.backtracks = 0

    def warna_berikutnya(self, k: int) -> None:
        """WarnaBerikutnya(k): put the next valid color in x[k], or 0 if none is left."""
        x, m, nbr_k = self.x, self.m, self.nbr[k]
        while True:  # while not stop
            x[k] = (x[k] + 1) % (m + 1)  # warna berikutnya
            if x[k] == 0:  # semua warna telah terpakai
                return
            self.checks += 1
            xk = x[k]
            for j in nbr_k:  # periksa warna simpul-simpul tetangganya
                if x[j] == xk:  # GRAF[k,j] and x[k] = x[j]  -> keluar
                    break
            else:  # j = n+1: all neighbours have a different color
                return

    def pewarnaan_graf(self, k: int) -> bool:
        """PewarnaanGraf(k): returns True once a complete coloring is found."""
        x = self.x
        while True:  # while not stop
            self.warna_berikutnya(k)  # isi x[k] dengan sebuah warna
            if x[k] == 0:  # tidak ada warna lagi -> stop (runut-balik ke k-1)
                self.backtracks += 1
                return False
            self.nodes += 1
            if (self.nodes & CHECK_MASK) == 0 and self.deadline.expired():
                raise SearchTimeout
            if k == self.n - 1:  # seluruh simpul sudah diwarnai -> CetakSolusi
                return True  # deviation 1: stop at the first solution
            if self.pewarnaan_graf(k + 1):  # warnai simpul berikutnya
                return True


def m_coloring(graph: ConflictGraph, m: int, order=None, timeout: float | None = None):
    """Decision version. Returns (coloring or None, stats dict). Raises SearchTimeout."""
    order = list(order) if order is not None else list(range(graph.n))
    pos = {v: i for i, v in enumerate(order)}
    nbr = [sorted(pos[u] for u in graph.adj[v]) for v in order]
    s = _MColoring(nbr, m, Deadline(timeout))
    _ensure_recursion(graph.n)
    ok = graph.n == 0 or s.pewarnaan_graf(0)
    coloring = None
    if ok:
        coloring = [0] * graph.n
        for i, v in enumerate(order):
            coloring[v] = s.x[i]
    return coloring, {"nodes": s.nodes, "checks": s.checks, "backtracks": s.backtracks}


def _ensure_recursion(n: int) -> None:
    need = 2 * n + 200
    if sys.getrecursionlimit() < need:
        sys.setrecursionlimit(need)


def backtracking(graph: ConflictGraph, timeout: float | None = 60.0, order: str = "degree", **_):
    deadline = Deadline(timeout)
    res = base_result("backtracking", graph)
    n = graph.n
    vorder = welsh_powell_order(graph) if order == "degree" else list(range(n))
    greedy = welsh_powell(graph)
    lb, ub = lower_bound(graph), greedy.slots
    res.lb, res.ub = lb, ub
    best, best_slots = greedy.coloring, ub
    if n == 0:
        res.slots, res.coloring, res.optimal_proven = 0, [], True
        res.time_ms = deadline.elapsed_ms()
        return res

    pos = {v: i for i, v in enumerate(vorder)}
    nbr = [sorted(pos[u] for u in graph.adj[v]) for v in vorder]
    _ensure_recursion(n)
    proven = True
    note = "order=" + order
    if lb >= ub:
        note += "; LB = UB, greedy already optimal"
    for m in range(lb, ub):
        s = _MColoring(nbr, m, deadline)
        try:
            ok = s.pewarnaan_graf(0)
        except SearchTimeout:
            ok = None
        res.nodes_expanded += s.nodes
        res.color_checks += s.checks
        res.backtracks += s.backtracks
        if ok is None:
            proven = False
            res.timed_out = True
            res.lb = m  # all m' < m were proven impossible
            note += f"; timeout while testing m={m}"
            break
        if ok:
            coloring = [0] * n
            for i, v in enumerate(vorder):
                coloring[v] = s.x[i]
            best, best_slots = coloring, len(set(coloring))
            res.lb = m
            note += f"; found m={m}"
            break
        res.lb = m + 1  # m colors impossible
    res.coloring = best
    res.slots = best_slots
    res.optimal_proven = proven
    res.note = note
    res.time_ms = deadline.elapsed_ms()
    return res
