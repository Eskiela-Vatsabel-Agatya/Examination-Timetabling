"""Shared result record, wall-clock deadline, and timing helpers."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field


class Deadline:
    """Wall-clock time limit checked *inside* the search loops.

    Threads/signals are unreliable on Windows, so every search polls ``expired()`` every few
    hundred/thousand nodes instead.
    """

    def __init__(self, timeout_s: float | None):
        self.start = time.perf_counter()
        self.timeout_s = timeout_s
        self.limit = None if timeout_s is None else self.start + timeout_s

    def expired(self) -> bool:
        return self.limit is not None and time.perf_counter() >= self.limit

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self.start) * 1000.0


class SearchTimeout(Exception):
    """Raised inside a recursive search to unwind when the deadline passes."""


@dataclass
class Result:
    algorithm: str
    instance: str
    n: int
    edges: int
    density: float
    slots: int | None
    optimal_proven: bool
    time_ms: float
    nodes_expanded: int = 0
    backtracks: int = 0
    pruned: int = 0
    color_checks: int = 0
    timed_out: bool = False
    skipped: bool = False
    lb: int | None = None  # best lower bound on chi(G) known when the run ended
    ub: int | None = None  # upper bound used (greedy) by exact methods
    note: str = ""
    coloring: list[int] | None = field(default=None, repr=False)

    def schedule(self, labels: list[str]) -> dict[str, int]:
        """Mapping course_code -> slot."""
        if self.coloring is None:
            return {}
        return {labels[v]: c for v, c in enumerate(self.coloring)}

    def row(self) -> dict:
        """Flat dict for CSV output (coloring omitted)."""
        d = asdict(self)
        d.pop("coloring")
        d["time_ms"] = round(d["time_ms"], 3)
        d["density"] = round(d["density"], 4)
        return d


CSV_FIELDS = [
    "algorithm", "instance", "n", "edges", "density", "slots", "optimal_proven", "time_ms",
    "nodes_expanded", "backtracks", "pruned", "color_checks", "timed_out", "skipped", "lb", "ub",
    "note",
]


def base_result(algorithm: str, graph, **kw) -> Result:
    return Result(
        algorithm=algorithm,
        instance=graph.name,
        n=graph.n,
        edges=graph.num_edges,
        density=graph.density,
        slots=None,
        optimal_proven=False,
        time_ms=0.0,
        **kw,
    )
