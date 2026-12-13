"""Random problem generator for the "Random problem" button."""
from __future__ import annotations

import random
from typing import List, Optional

from solvers.dual_simplex import DualSimplexSolver
from solvers.primal_simplex import PrimalSimplexSolver
from utils.fractions_tableau import SimplexDict, var_index
from utils.problem import LPProblem

MAX_ATTEMPTS = 500


def generate_random_problem(
    problem_type: str,
    n_vars: int = 2,
    n_constraints: int = 2,
    seed: Optional[int] = None,
    require_fractional: bool = False,
) -> LPProblem:
    """Generate a small, well-behaved instance for the given algorithm.

    Primal-type instances: c in [1,6], A in [1,4], b in [4,16]; the LP
    relaxation is feasible and bounded. Dual simplex instances start dual
    feasible and primal infeasible. With require_fractional, the LP optimum is
    fractional (so cuts / branching actually happen). Falls back to a fixed
    instance if sampling keeps failing.
    """
    rng = random.Random(seed)
    sample = _sample_dual if problem_type == "dual_simplex" else _sample_primal
    for _ in range(MAX_ATTEMPTS):
        prob = sample(rng, problem_type, n_vars, n_constraints, require_fractional)
        if prob is not None:
            return prob
    return _fallback(problem_type, n_vars, n_constraints)


def _ints(rng: random.Random, lo: int, hi: int, n: int) -> List[int]:
    return [rng.randint(lo, hi) for _ in range(n)]


def _has_fractional_optimum(d: SimplexDict, n_vars: int) -> bool:
    return any(d.rhs[v].denominator != 1 for v in d.basic_vars if var_index(v) <= n_vars)


def _sample_primal(rng, problem_type, n_vars, n_constraints, require_fractional) -> Optional[LPProblem]:
    prob = LPProblem(
        name=f"random_{problem_type}",
        n_vars=n_vars,
        n_constraints=n_constraints,
        c=_ints(rng, 1, 6, n_vars),
        A=[_ints(rng, 1, 4, n_vars) for _ in range(n_constraints)],
        b=_ints(rng, 4, 16, n_constraints),
    )
    res = PrimalSimplexSolver().solve(prob.to_simplex_dict())
    if res.status != "optimal":
        return None
    if require_fractional and not _has_fractional_optimum(res.optimal_dict, n_vars):
        return None
    return prob


def _sample_dual(rng, problem_type, n_vars, n_constraints, require_fractional) -> Optional[LPProblem]:
    """Dual feasible at start (c <= 0), primal infeasible (some b < 0)."""
    c = [-v for v in _ints(rng, 1, 6, n_vars)]
    x_star = _ints(rng, 1, 5, n_vars)
    A = [_ints(rng, -4, 4, n_vars) for _ in range(n_constraints)]
    if any(all(a == 0 for a in row) for row in A):
        return None
    b = [sum(a * x for a, x in zip(row, x_star)) for row in A]
    if not any(v < 0 for v in b):
        return None
    prob = LPProblem(name="random_dual_simplex", n_vars=n_vars, n_constraints=n_constraints, c=c, A=A, b=b)
    d = prob.to_simplex_dict()
    if not d.is_dual_feasible() or d.is_primal_feasible():
        return None
    res = DualSimplexSolver().solve(d)
    if res.status != "optimal" or not res.steps:
        return None
    if require_fractional and not _has_fractional_optimum(res.optimal_dict, n_vars):
        return None
    return prob


def _fallback(problem_type: str, n_vars: int, n_constraints: int) -> LPProblem:
    """Fixed instances padded to the requested dimensions."""
    dual = problem_type == "dual_simplex"
    if dual:
        base_c, base_A, base_b = [-1, -2], [[-1, -1], [1, -2]], [-3, -1]
    elif problem_type in ("branch_and_bound", "cutting_planes"):
        base_c, base_A, base_b = [1, 8], [[3, 6]], [16]
    else:
        base_c, base_A, base_b = [2, 3], [[1, 1], [2, 1]], [4, 6]

    # Extra variables inherit the sign pattern of the base instance.
    c = [base_c[j] if j < len(base_c) else (-1 if dual else 1) for j in range(n_vars)]
    A: List[List[int]] = []
    b: List[int] = []
    for i in range(n_constraints):
        if i < len(base_A):
            A.append([base_A[i][j] if j < len(base_A[i]) else (0 if dual else 1) for j in range(n_vars)])
            b.append(base_b[i])
        elif dual:  # extra constraint: -(x_1 + ... + x_n) <= -(3 + i)
            A.append([-1] * n_vars)
            b.append(-3 - i)
        else:  # extra constraint: x_1 + ... + x_n <= 10 + i
            A.append([1] * n_vars)
            b.append(10 + i)
    return LPProblem(name="fallback", n_vars=n_vars, n_constraints=n_constraints, c=c, A=A, b=b)
