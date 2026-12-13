"""Browser entry points (called from the Pyodide worker): JSON in, JSON out."""
from __future__ import annotations

import json
from typing import Any, Callable, Dict

from latex_engine.branch_and_bound_tex import write_branch_and_bound
from latex_engine.cutting_planes_tex import write_cutting_planes
from latex_engine.dual_simplex_tex import write_dual_simplex
from latex_engine.primal_simplex_tex import write_primal_simplex
from solvers.branch_and_bound import BranchAndBoundSolver
from solvers.cutting_planes import CuttingPlanesSolver
from solvers.dual_simplex import DualSimplexSolver
from solvers.primal_simplex import PrimalSimplexSolver
from utils.bundle import build_zip
from utils.problem import LPProblem
from utils.random_problem import generate_random_problem

OPTIONS = {
    "cutSelection": ("first_valid", "objective_function", "largest_rhs"),
    "varSelection": ("smallest_index", "most_fractional"),
    "nodeSelection": ("fifo", "lifo", "best_bound"),
    "childOrder": ("down_first", "up_first"),
}
DEFAULTS = {"cutSelection": "largest_rhs", "varSelection": "smallest_index",
            "nodeSelection": "fifo", "childOrder": "down_first"}
UNBOUNDED_RELAXATION = (
    "The LP relaxation is unbounded, so {name} cannot start. "
    "Add a constraint that bounds the feasible region."
)


def _option(payload: Dict[str, Any], key: str) -> str:
    value = payload.get(key) or DEFAULTS[key]
    if value not in OPTIONS[key]:
        raise ValueError(f"Unknown {key}: {value}")
    return value


def _problem(payload: Dict[str, Any]) -> LPProblem:
    try:
        return LPProblem(
            name=str(payload.get("title") or "Bomberino Exercise"),
            n_vars=int(payload["nVars"]),
            n_constraints=int(payload["nConstraints"]),
            c=[int(v) for v in payload["c"]],
            A=[[int(v) for v in row] for row in payload["A"]],
            b=[int(v) for v in payload["b"]],
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("All coefficients must be integers.") from exc


def _primal(problem: LPProblem, payload: Dict[str, Any]):
    result = PrimalSimplexSolver().solve(problem.to_simplex_dict())
    return result, write_primal_simplex(problem, result, problem.name), len(result.steps)


def _dual(problem: LPProblem, payload: Dict[str, Any]):
    d = problem.to_simplex_dict()
    if not d.is_dual_feasible():
        raise ValueError("Dual Simplex needs a dual-feasible initial dictionary: "
                         "use objective coefficients <= 0.")
    result = DualSimplexSolver().solve(d)
    return result, write_dual_simplex(problem, result, problem.name), len(result.steps)


def _cutting(problem: LPProblem, payload: Dict[str, Any]):
    solver = CuttingPlanesSolver(cut_selection=_option(payload, "cutSelection"))
    result = solver.solve(problem.to_simplex_dict(), problem.n_vars)
    if result.lp_relaxation.status == "unbounded":
        raise ValueError(UNBOUNDED_RELAXATION.format(name="Cutting Planes"))
    return result, write_cutting_planes(problem, result, problem.name), len(result.cuts)


def _branching(problem: LPProblem, payload: Dict[str, Any]):
    opts = {k: _option(payload, key) for k, key in
            (("var_selection", "varSelection"), ("node_selection", "nodeSelection"),
             ("child_order", "childOrder"))}
    result = BranchAndBoundSolver(**opts).solve(problem.to_simplex_dict(), problem.n_vars)
    if result.root_lp is not None and result.root_lp.status == "unbounded":
        raise ValueError(UNBOUNDED_RELAXATION.format(name="Branch and Bound"))
    tex = write_branch_and_bound(problem, result, problem.name, **opts)
    return result, tex, max(0, len(result.nodes) - 1)


ALGORITHMS: Dict[str, Callable] = {
    "primal_simplex": _primal,
    "dual_simplex": _dual,
    "cutting_planes": _cutting,
    "branch_and_bound": _branching,
}


def solve(payload_json: str) -> str:
    """Solve and write the LaTeX document. Errors come back as {"error": msg}."""
    try:
        payload = json.loads(payload_json)
        algo = payload.get("algo")
        if algo not in ALGORITHMS:
            raise ValueError(f"Unknown algorithm: {algo}")
        problem = _problem(payload)
        problem.validate(allow_negative_b=(algo == "dual_simplex"))
        result, tex, iterations = ALGORITHMS[algo](problem, payload)
        return json.dumps({
            "status": result.status,
            "optimalValue": None if result.optimal_value is None else str(result.optimal_value),
            "iterations": iterations,
            "solution": {k: str(v) for k, v in sorted((result.solution or {}).items())},
            "tex": tex,
        })
    except ValueError as exc:
        return json.dumps({"error": str(exc)})


def lucky(payload_json: str) -> str:
    """A random instance suited to the chosen algorithm and dimensions."""
    try:
        payload = json.loads(payload_json)
        algo = payload.get("algo")
        if algo not in ALGORITHMS:
            raise ValueError(f"Unknown algorithm: {algo}")
        problem = generate_random_problem(
            algo,
            n_vars=int(payload["nVars"]),
            n_constraints=int(payload["nConstraints"]),
            require_fractional=algo in ("branch_and_bound", "cutting_planes"),
        )
        return json.dumps({"c": problem.c, "A": problem.A, "b": problem.b})
    except (KeyError, ValueError) as exc:
        return json.dumps({"error": str(exc)})


def zip_sources(tex: str) -> bytes:
    return build_zip(tex)
