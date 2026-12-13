"""Record golden outputs from the ORIGINAL Bomberino server code.

Usage (with the original project's virtualenv, which has numpy):
    python tools/make_golden.py <path-to-original-newUI> tests/golden.json.gz

The new Pyodide code must reproduce every .tex byte for byte
(see tools/check_golden.py).
"""
from __future__ import annotations

import gzip
import itertools
import json
import sys
from pathlib import Path

SRC = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2])
sys.path.insert(0, str(SRC))

from server import problem_to_payload, solve_problem  # noqa: E402
from utils.random_problem import generate_random_problem  # noqa: E402

SHAPES = [(2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (3, 3)]
BB_COMBOS = list(itertools.product(
    ["smallest_index", "most_fractional"], ["fifo", "lifo", "best_bound"], ["down_first", "up_first"]))
CUTS = ["first_valid", "objective_function", "largest_rhs"]

# Hand-made edge cases: (algo, c, A, b)
EDGE = [
    ("primal_simplex", [1, 1], [[-1, 1]], [2]),                      # unbounded
    ("primal_simplex", [0, 0], [[1, 1], [1, 2]], [4, 6]),            # already optimal
    ("primal_simplex", [2, 3, 1], [[1, 1, 1], [2, 1, 0], [0, 1, 3]], [4, 6, 0]),  # degenerate
    ("dual_simplex", [-1, -1], [[-1, -1], [1, 1]], [-4, 2]),         # infeasible
    ("dual_simplex", [-2, -3], [[1, 1], [2, 1]], [4, 6]),            # already optimal
    ("branch_and_bound", [1, 1], [[2, 2]], [1]),                     # integer at root (x=0)
    ("branch_and_bound", [1, 1], [[-2, 2], [2, -2]], [1, -1]),       # infeasible ILP region
    ("branch_and_bound", [1, 1], [[-1, 1]], [2]),                    # unbounded relaxation
    ("cutting_planes", [1, 1], [[-1, 1]], [2]),                      # unbounded relaxation
    ("cutting_planes", [3, 2], [[2, 2], [2, -2]], [9, 3]),
    ("branch_and_bound", [5, 4, 3], [[2, 3, 1], [4, 1, 2], [3, 4, 2]], [5, 11, 8]),
]


def base(algo, nv, nc, title):
    return {"algo": algo, "title": title, "nVars": nv, "nConstraints": nc,
            "cutSelection": "largest_rhs", "varSelection": "smallest_index",
            "nodeSelection": "fifo", "childOrder": "down_first"}


cases = []


def record(payload):
    try:
        res = solve_problem(dict(payload, buildPdf=False))
        out = {k: res[k] for k in ("status", "optimalValue", "iterations", "solution", "tex")}
    except Exception as exc:  # errors are part of the contract too
        out = {"error": str(exc)}
    cases.append({"payload": payload, "expected": out})


for algo in ["primal_simplex", "dual_simplex", "cutting_planes", "branch_and_bound"]:
    for k, (nv, nc) in enumerate(SHAPES):
        for rep in range(3):
            seed = 7919 * (k + 1) + 104729 * rep + len(algo)
            prob = generate_random_problem(
                algo, n_vars=nv, n_constraints=nc, seed=seed,
                require_fractional=algo in ("branch_and_bound", "cutting_planes"))
            p = base(algo, nv, nc, f"Golden {algo} {nv}x{nc} #{rep}") | {
                "c": [int(x) for x in prob.c], "A": [[int(x) for x in r] for r in prob.A],
                "b": [int(x) for x in prob.b]}
            if algo == "branch_and_bound":
                for vs, ns, co in BB_COMBOS[rep::3]:
                    record(p | {"varSelection": vs, "nodeSelection": ns, "childOrder": co})
            elif algo == "cutting_planes":
                for cut in CUTS:
                    record(p | {"cutSelection": cut})
            else:
                record(p)

for i, (algo, c, A, b) in enumerate(EDGE):
    record(base(algo, len(c), len(A), f"Edge case {i}") | {"c": c, "A": A, "b": b})

# Titles that need escaping
record(base("primal_simplex", 2, 2, r"Sheet #1: 50% off & {braces} \ x_1 ~ ^") |
       {"c": [3, 2], "A": [[1, 1], [2, 1]], "b": [4, 6]})

OUT.parent.mkdir(parents=True, exist_ok=True)
with gzip.open(OUT, "wt", encoding="utf-8") as fh:
    json.dump(cases, fh)
print(f"{len(cases)} cases -> {OUT}")
print({s: sum(1 for c in cases if c['expected'].get('status') == s) for s in
       {c['expected'].get('status', 'error') for c in cases}},
      sum(1 for c in cases if 'error' in c['expected']), "errors")
