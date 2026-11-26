"""Input/output: enrollment CSV, Toronto benchmark (.crs/.stu), schedule CSV."""

from __future__ import annotations

import csv
import datetime as _dt
import os
from collections import OrderedDict

from .graph import ConflictGraph


def read_enrollment_rows(path: str) -> list[tuple[str, str]]:
    """Read ``student_id,course_code`` rows. A header row is detected and skipped."""
    rows: list[tuple[str, str]] = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for i, rec in enumerate(csv.reader(fh)):
            if not rec or all(not c.strip() for c in rec):
                continue
            if len(rec) < 2:
                raise ValueError(f"{path}:{i + 1}: expected 'student_id,course_code', got {rec!r}")
            sid, code = rec[0].strip(), rec[1].strip()
            if i == 0 and sid.lower() in {"student_id", "student", "nim", "id"}:
                continue
            if not sid or not code:
                continue
            rows.append((sid, code))
    return rows


def graph_from_rows(rows, name: str = "graph", labels=None) -> ConflictGraph:
    groups: "OrderedDict[str, list[str]]" = OrderedDict()
    first_seen: list[str] = []
    seen: set[str] = set()
    for sid, code in rows:
        groups.setdefault(sid, []).append(code)
        if code not in seen:
            seen.add(code)
            first_seen.append(code)
    return ConflictGraph.from_groups(groups.values(), labels=labels or first_seen, name=name)


def read_enrollment_csv(path: str, name: str | None = None) -> ConflictGraph:
    """Conflict graph from an enrollment CSV; vertices in order of first appearance."""
    name = name or os.path.splitext(os.path.basename(path))[0]
    return graph_from_rows(read_enrollment_rows(path), name=name)


def read_toronto(prefix: str, name: str | None = None) -> ConflictGraph:
    """Read a Toronto/Carter instance from ``<prefix>.crs`` and ``<prefix>.stu``.

    * ``.crs``: ``exam_id num_students`` per line; defines the vertex set and its order.
    * ``.stu``: one student per line, space-separated exam ids. Blank lines and trailing spaces
      are ignored; duplicate exam ids on one line are counted once (known issue in some versions);
      every pair of exams on a line is an edge (deduplicated across students).

    Exam ids are normalised with ``int()`` so ``0001`` and ``1`` are the same exam.
    """
    if prefix.endswith(".crs") or prefix.endswith(".stu"):
        prefix = prefix[:-4]
    name = name or os.path.basename(prefix)
    labels: list[str] = []
    with open(prefix + ".crs", encoding="ascii", errors="replace") as fh:
        for line in fh:
            parts = line.split()
            if parts:
                labels.append(str(int(parts[0])))
    groups: list[list[str]] = []
    with open(prefix + ".stu", encoding="ascii", errors="replace") as fh:
        for line in fh:
            parts = line.split()
            if parts:
                groups.append([str(int(p)) for p in parts])
    return ConflictGraph.from_groups(groups, labels=labels, name=name)


def load_graph(input_csv: str | None = None, toronto: str | None = None) -> ConflictGraph:
    if (input_csv is None) == (toronto is None):
        raise ValueError("give exactly one of --input (CSV) or --toronto (prefix)")
    return read_enrollment_csv(input_csv) if input_csv else read_toronto(toronto)


def write_schedule_csv(path: str, graph: ConflictGraph, coloring, slot_labels=None) -> None:
    """Write ``course_code,slot`` (plus ``date_time`` if slot labels are given)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        header = ["course_code", "slot"] + (["date_time"] if slot_labels else [])
        w.writerow(header)
        for v in sorted(range(graph.n), key=lambda x: (coloring[x], x)):
            row = [graph.labels[v], coloring[v]]
            if slot_labels:
                row.append(slot_labels[coloring[v] - 1])
            w.writerow(row)


def slot_calendar(num_slots: int, start_date: str, slot_times: str) -> list[str]:
    """Map slot 1..k to ``YYYY-MM-DD HH:MM`` strings, skipping Saturdays and Sundays."""
    times = [t.strip() for t in slot_times.split(",") if t.strip()]
    if not times:
        raise ValueError("--slot-times needs at least one time, e.g. '08:00,13:00'")
    day = _dt.date.fromisoformat(start_date)
    out: list[str] = []
    while len(out) < num_slots:
        if day.weekday() < 5:
            for t in times:
                if len(out) < num_slots:
                    out.append(f"{day.isoformat()} {t}")
        day += _dt.timedelta(days=1)
    return out
