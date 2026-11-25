"""Branch and Bound (B&B) for minimum-slot exam timetabling: least-cost search.

Follows the lecturer's definition (``8. Algoritma Branch and Bound``):

    "B&B: BFS + least cost search". Every node i gets a cost c^(i) = nilai taksiran (estimate) of
    the cheapest path to a goal through i. The next node to expand is not the next one in
    generation order (FIFO, pure BFS) but the live node with the *smallest* cost.

    Algoritma Global Branch & Bound
    1. Masukkan simpul akar ke dalam antrian Q. Jika simpul akar adalah simpul solusi, stop.
    2. Jika Q kosong, tidak ada solusi. Stop.
    3. Pilih dari Q simpul i yang mempunyai c^(i) paling kecil.
    4. Jika i simpul solusi, solusi ditemukan, stop. Jika bukan, bangkitkan semua anaknya.
    5. Untuk setiap anak j dari i, hitung c^(j) dan masukkan ke Q.
    6. Kembali ke langkah 2.

This is *not* depth-first search with pruning (that is backtracking with a bounding function).
Q is a priority queue (``heapq``) of live nodes (simpul hidup); the popped node is the E-node
(simpul-E).

Design for graph coloring
-------------------------
* **State-space tree.** Level i assigns a color to the i-th vertex of the order (Welsh-Powell
  order, the same as greedy and backtracking). A node is a partial coloring of the first ``depth``
  vertices; a goal node (simpul solusi) colors all n vertices.
* **Children.** For the E-node with ``used`` colors, a child may take any existing color
  1..used that does not clash with an already-colored neighbour, or exactly one *new* color
  ``used + 1``. Colors are interchangeable (any permutation of the slot numbers is the same
  timetable), so allowing only the next new color removes all equivalent permuted colorings
  (symmetry breaking) and shrinks the tree by up to a factor of m!. Clashing children are never
  generated (they violate the constraints).
* **Cost (nilai taksiran).** c^(node) = max(used colors in the partial coloring, LB), where LB is
  the size of a heuristic clique. A completion of the node can never use fewer colors than it
  already uses, and no coloring of G uses fewer than LB colors, so c^ never overestimates the
  final number of colors (it is admissible). Hence the first goal node popped from Q has the least
  possible cost, i.e. it is optimal.
* **Priority.** Q is ordered by (c^, -depth, insertion counter): least cost first; among equal
  cost the deeper node first (keeps the frontier small, reaches goal nodes sooner); then FIFO.
* **Bound.** UB = the Welsh-Powell result (the incumbent / best known solution). Children with
  c^ >= UB cannot beat it and are not inserted (counted as ``pruned``). When a complete coloring
  better than UB is generated it becomes the new incumbent and UB drops. As in the slide's TSP
  example ("semua simpul hidup yang nilainya lebih besar ... dibunuh"), a popped live node whose
  c^ is no longer below UB is killed (also counted as ``pruned``).
* **Termination.** (a) UB = LB at the start: greedy is already proven optimal, return at once.
  (b) A goal node is popped: optimal. (c) Q becomes empty: no coloring beats the incumbent, so the
  incumbent (usually the greedy coloring) is optimal.
* **Guards.** A wall-clock timeout and a maximum number of live nodes (memory). On either, the
  incumbent is returned with ``optimal_proven=False`` and ``timed_out=True``; ``lb`` then holds
  the smallest c^ still in Q, which is a proven lower bound on chi(G).

Counters: ``nodes_expanded`` = nodes popped as E-node and expanded, ``pruned`` = children not
inserted because c^ >= UB plus live nodes killed when popped, ``color_checks`` = candidate colors
examined. Worst case time and memory are exponential in n.
"""

from __future__ import annotations

import heapq
from itertools import count

from .graph import ConflictGraph, lower_bound, welsh_powell_order
from .greedy import welsh_powell
from .metrics import Deadline, base_result

CHECK_MASK = 255
DEFAULT_MAX_LIVE = 2_000_000


def branch_and_bound(
    graph: ConflictGraph,
    timeout: float | None = 60.0,
    order: str = "degree",
    max_live: int = DEFAULT_MAX_LIVE,
    trace=None,
    **_,
):
    """Least-cost B&B. ``trace``: optional callable(event: dict) used by the HTML demo."""
    deadline = Deadline(timeout)
    res = base_result("bnb", graph)
    n = graph.n
    vorder = welsh_powell_order(graph) if order == "degree" else list(range(n))
    pos = {v: i for i, v in enumerate(vorder)}
    # prev_nbr[d] = positions p < d adjacent to the vertex colored at depth d
    prev_nbr = [[pos[u] for u in graph.adj[v] if pos[u] < d] for d, v in enumerate(vorder)]

    greedy = welsh_powell(graph)
    lb = lower_bound(graph)
    ub = greedy.slots
    res.lb, res.ub = lb, ub
    best_cols: bytes | None = None  # incumbent found by B&B itself (positions order)
    note = "order=" + order

    def emit(**ev):
        if trace is not None:
            trace(ev)

    def finish(proven: bool, timed_out: bool, extra: str = ""):
        if best_cols is not None:
            col = [0] * n
            for i, v in enumerate(vorder):
                col[v] = best_cols[i]
            res.coloring = col
        else:
            res.coloring = greedy.coloring
        res.slots = len(set(res.coloring)) if n else 0
        res.optimal_proven = proven
        res.timed_out = timed_out
        res.note = note + extra
        res.time_ms = deadline.elapsed_ms()
        return res

    emit(kind="start", lb=lb, ub=ub, order=[graph.labels[v] for v in vorder],
         greedy=list(greedy.coloring) if greedy.coloring else [])
    if n == 0:
        res.coloring = []
        return finish(True, False)
    if ub <= lb:  # early exit: greedy meets the lower bound
        res.lb = ub
        emit(kind="early_exit", lb=lb, ub=ub)
        return finish(True, False, "; LB = UB, greedy already optimal")
    if ub > 255:
        raise ValueError("more than 255 colors not supported by the compact node encoding")

    tie = count()
    root_cost = max(0, lb)
    # heap entry: (c_hat, -depth, counter, used, colors-as-bytes, node_id)
    node_ids = count()
    root_id = next(node_ids)
    q = [(root_cost, 0, next(tie), 0, b"", root_id)]
    emit(kind="push", id=root_id, parent=None, depth=0, color=None, used=0, cost=root_cost)
    expanded = pruned = checks = 0
    popped = 0
    while q:  # step 2: Q not empty
        popped += 1
        if (popped & CHECK_MASK) == 0 and deadline.expired():
            res.lb = min(q[0][0], ub)
            res.nodes_expanded, res.pruned, res.color_checks = expanded, pruned, checks
            return finish(False, True, f"; timeout, {len(q)} live nodes left")
        cost, negd, _, used, cols, nid = heapq.heappop(q)  # step 3: least c^
        depth = -negd
        if depth == n:  # step 4: simpul solusi -> stop
            best_cols = cols
            res.lb = cost
            res.nodes_expanded, res.pruned, res.color_checks = expanded, pruned, checks
            if trace is not None:
                emit(kind="goal", id=nid, cost=cost, queue=_q_snapshot(q))
            return finish(True, False, "; goal node popped (optimal)")
        if cost >= ub:  # incumbent improved after this node was inserted: kill it
            pruned += 1
            if trace is not None:
                emit(kind="kill", id=nid, cost=cost, ub=ub)
            continue
        expanded += 1
        if trace is not None:
            emit(kind="enode", id=nid, depth=depth, cost=cost, queue=_q_snapshot(q))
        forbidden = {cols[p] for p in prev_nbr[depth]}
        for c in range(1, used + 2):  # existing colors + exactly one new color
            checks += 1
            if c in forbidden:
                if trace is not None:
                    emit(kind="clash", parent=nid, depth=depth + 1, color=c)
                continue
            nu = used if c <= used else c
            ch = nu if nu > lb else lb  # c^(child) = max(used, LB)
            if ch >= ub:  # bound: cannot beat the incumbent
                pruned += 1
                if trace is not None:
                    emit(kind="prune", parent=nid, depth=depth + 1, color=c, used=nu, cost=ch, ub=ub)
                continue
            child = cols + bytes((c,))
            cid = next(node_ids)
            heapq.heappush(q, (ch, -(depth + 1), next(tie), nu, child, cid))
            if trace is not None:
                emit(kind="push", id=cid, parent=nid, depth=depth + 1, color=c, used=nu, cost=ch)
            if depth + 1 == n:  # complete coloring better than the incumbent
                best_cols, ub = child, nu
                if trace is not None:
                    emit(kind="incumbent", id=cid, ub=ub)
        if len(q) > max_live:
            res.lb = min(q[0][0], ub)
            res.nodes_expanded, res.pruned, res.color_checks = expanded, pruned, checks
            return finish(False, True, f"; live-node limit {max_live} reached")
    # Q empty: nothing beats the incumbent
    res.lb = ub
    res.nodes_expanded, res.pruned, res.color_checks = expanded, pruned, checks
    if trace is not None:
        emit(kind="empty", ub=ub)
    return finish(True, False, "; queue empty, incumbent optimal")


def _q_snapshot(q, limit=50):
    """Live nodes sorted by priority (only used for small traces)."""
    return [(e[5], e[0]) for e in sorted(q)[:limit]]
