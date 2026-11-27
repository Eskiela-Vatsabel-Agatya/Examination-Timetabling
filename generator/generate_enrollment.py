"""Seeded synthetic enrollment generator (students x courses).

Each student takes k courses, k drawn uniformly from [min_per_student, max_per_student]; the
courses are drawn without replacement, uniformly or with a "popular course" skew (weight of
course i proportional to 1 / (i+1)^skew). The same parameters + seed always give the same data.

Usage:
    python generator/generate_enrollment.py --courses 50 --students 250 \
        --min-per-student 3 --max-per-student 6 --seed 1 --out data/synthetic/x.csv

A sidecar ``<out>.json`` stores the parameters so the experiment is reproducible.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random


def course_codes(n_courses: int) -> list[str]:
    width = max(3, len(str(n_courses)))
    return [f"C{i + 1:0{width}d}" for i in range(n_courses)]


def generate_enrollment(
    n_courses: int,
    n_students: int,
    min_per_student: int = 3,
    max_per_student: int = 6,
    seed: int = 0,
    skew: float = 0.0,
) -> list[tuple[str, str]]:
    """Return a list of (student_id, course_code) rows."""
    if not 1 <= min_per_student <= max_per_student:
        raise ValueError("need 1 <= min_per_student <= max_per_student")
    rng = random.Random(seed)
    codes = course_codes(n_courses)
    weights = [1.0 / (i + 1) ** skew for i in range(n_courses)] if skew > 0 else None
    rows: list[tuple[str, str]] = []
    for s in range(n_students):
        k = min(rng.randint(min_per_student, max_per_student), n_courses)
        if weights is None:
            chosen = rng.sample(range(n_courses), k)
        else:
            chosen, pool, w = [], list(range(n_courses)), list(weights)
            for _ in range(k):
                i = rng.choices(range(len(pool)), weights=w)[0]
                chosen.append(pool.pop(i))
                w.pop(i)
        sid = f"S{s + 1:05d}"
        for c in sorted(chosen):
            rows.append((sid, codes[c]))
    return rows


def write_csv(rows, path: str, params: dict | None = None) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["student_id", "course_code"])
        w.writerows(rows)
    if params is not None:
        with open(os.path.splitext(path)[0] + ".json", "w", encoding="utf-8") as fh:
            json.dump(params, fh, indent=2)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--courses", type=int, required=True)
    ap.add_argument("--students", type=int, required=True)
    ap.add_argument("--min-per-student", type=int, default=3)
    ap.add_argument("--max-per-student", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skew", type=float, default=0.0, help="popular-course skew (0 = uniform)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rows = generate_enrollment(a.courses, a.students, a.min_per_student, a.max_per_student,
                               a.seed, a.skew)
    params = {k: v for k, v in vars(a).items() if k != "out"}
    write_csv(rows, a.out, params)
    print(f"wrote {len(rows)} enrollments ({a.students} students, {a.courses} courses) to {a.out}")


if __name__ == "__main__":
    main()
