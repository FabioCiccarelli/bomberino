from __future__ import annotations
from dataclasses import dataclass, field
from fractions import Fraction
from math import gcd, lcm
from typing import Dict, List, Literal, Optional

from utils.fractions_tableau import SimplexDict, frac_part, var_index
from solvers.primal_simplex import PrimalSimplexSolver, PrimalSolveResult
from solvers.dual_simplex import DualSimplexSolver, DualSolveResult


CutSelectionStrategy = Literal["first_valid", "objective_function", "largest_rhs"]


@dataclass
class GomoryCut:
    """One Gomory cut derived from a dictionary row or the objective row."""
    source_kind: Literal["row", "objective"]
    source_var: str
    row_index: Optional[int]
    bar_rhs: Fraction
    bar_coeffs: Dict[str, Fraction]
    f0: Fraction
    fj: Dict[str, Fraction]
    scaled_rhs: int
    scaled_fj: Dict[str, int]
    display_scale: int
    violation: Fraction
    cut_var: str


@dataclass
class CuttingPlanesResult:
    status: Literal["optimal", "infeasible", "max_cuts_reached"]
    lp_relaxation: PrimalSolveResult
    cuts: List[GomoryCut] = field(default_factory=list)
    dual_results: List[DualSolveResult] = field(default_factory=list)
    optimal_value: Optional[Fraction] = None
    solution: Optional[Dict[str, Fraction]] = None
    n_vars: int = 0          # original number of decision variables
    cut_selection: CutSelectionStrategy = "largest_rhs"


def _scaled_cut_terms(f0: Fraction, fj: Dict[str, Fraction]) -> tuple[Dict[str, int], int, int]:
    values = [f0] + [value for value in fj.values() if value != 0]
    scale = 1
    for value in values:
        scale = lcm(scale, value.denominator)

    scaled_coeffs = {
        var: int(scale * value)
        for var, value in fj.items()
        if value != 0
    }
    scaled_rhs = int(scale * f0)

    common_divisor = 0
    for value in [scaled_rhs, *scaled_coeffs.values()]:
        common_divisor = gcd(common_divisor, abs(value))
    common_divisor = max(common_divisor, 1)

    if common_divisor > 1:
        scaled_coeffs = {
            var: value // common_divisor
            for var, value in scaled_coeffs.items()
        }
        scaled_rhs //= common_divisor

    return scaled_coeffs, scaled_rhs, scale // common_divisor


def _build_gomory_cut(
    source_kind: Literal["row", "objective"],
    source_var: str,
    row_index: Optional[int],
    bar_rhs: Fraction,
    bar_coeffs: Dict[str, Fraction],
    cut_var: str,
) -> Optional[GomoryCut]:
    f0 = frac_part(bar_rhs)
    fj = {
        var: frac_part(coeff)
        for var, coeff in bar_coeffs.items()
    }
    if f0 == 0 and all(value == 0 for value in fj.values()):
        return None

    scaled_fj, scaled_rhs, display_scale = _scaled_cut_terms(f0, fj)
    return GomoryCut(
        source_kind=source_kind,
        source_var=source_var,
        row_index=row_index,
        bar_rhs=bar_rhs,
        bar_coeffs=bar_coeffs,
        f0=f0,
        fj=fj,
        scaled_rhs=scaled_rhs,
        scaled_fj=scaled_fj,
        display_scale=display_scale,
        violation=f0,
        cut_var=cut_var,
    )
def gomory_cut_candidates(d: SimplexDict, cut_var: str) -> List[GomoryCut]:
    candidates: List[GomoryCut] = []
    nonbasic = d.sorted_nonbasic()

    for row_index, basic in enumerate(d.sorted_basic(), start=1):
        rhs = d.rhs[basic]
        if rhs < 0 or rhs.denominator == 1:
            continue
        bar_coeffs = {
            var: -d.rows[basic].get(var, Fraction(0))
            for var in nonbasic
        }
        cut = _build_gomory_cut("row", basic, row_index, rhs, bar_coeffs, cut_var)
        if cut is not None:
            candidates.append(cut)

    objective_bar_coeffs = {
        var: -d.obj_coeffs.get(var, Fraction(0))
        for var in nonbasic
    }
    objective_cut = _build_gomory_cut(
        "objective",
        "z",
        None,
        d.obj_val,
        objective_bar_coeffs,
        cut_var,
    )
    if objective_cut is not None:
        candidates.append(objective_cut)

    return candidates


def select_gomory_cut(
    candidates: List[GomoryCut],
    cut_selection: CutSelectionStrategy = "largest_rhs",
) -> Optional[GomoryCut]:
    row_candidates = [candidate for candidate in candidates if candidate.source_kind == "row"]
    objective_candidate = next(
        (candidate for candidate in candidates if candidate.source_kind == "objective"),
        None,
    )

    if cut_selection == "first_valid":
        if row_candidates:
            return row_candidates[0]
        if objective_candidate is not None and objective_candidate.f0 > 0:
            return objective_candidate
        return None

    if cut_selection == "objective_function":
        if objective_candidate is not None and objective_candidate.f0 > 0:
            return objective_candidate
        return row_candidates[0] if row_candidates else None

    selectable = [candidate for candidate in candidates if candidate.f0 > 0]
    if not selectable:
        return None
    return max(selectable, key=lambda candidate: candidate.f0)


class CuttingPlanesSolver:
    """
    Gomory Cutting Planes algorithm.
    1. Solve LP relaxation with primal simplex.
    2. If solution is integer: done.
    3. Generate candidate Gomory cuts from the fractional rows and objective row.
    4. Select the cut with the largest violation, add it, and re-solve with dual simplex.
    5. Repeat up to max_cuts.
    """

    def __init__(
        self,
        max_cuts: int = 20,
        cut_selection: CutSelectionStrategy = "largest_rhs",
    ):
        self.max_cuts = max_cuts
        self.cut_selection = cut_selection

    def solve(self, d: SimplexDict, n_vars: int) -> CuttingPlanesResult:
        result = CuttingPlanesResult(status="optimal", n_vars=n_vars,
                                     lp_relaxation=PrimalSolveResult(status="optimal"),
                                     cut_selection=self.cut_selection)

        # Step 1: Primal simplex for LP relaxation
        ps = PrimalSimplexSolver()
        lp_result = ps.solve(d)
        result.lp_relaxation = lp_result

        if lp_result.status != "optimal":
            result.status = lp_result.status  # type: ignore
            return result

        current = lp_result.optimal_dict
        next_var_idx = max(var_index(v) for v in current.basic_vars + current.nonbasic_vars) + 1

        for _ in range(self.max_cuts):
            if current.is_integer_solution(n_vars):
                result.optimal_value = current.obj_val
                result.solution = {k: v for k, v in current.solution().items() if var_index(k) <= n_vars}
                return result

            cut_var = f"x_{next_var_idx}"
            candidates = gomory_cut_candidates(current, cut_var)
            cut = select_gomory_cut(candidates, self.cut_selection)

            if cut is None:
                # No valid cut can be generated — stop
                result.status = "max_cuts_reached"
                return result

            next_var_idx += 1
            result.cuts.append(cut)

            # Add the Gomory cut in its natural dictionary form. When we render
            # the standard-form row we scale after introducing the surplus
            # variable, so the primal dictionary itself stays unscaled.
            current = current.add_row(
                cut.cut_var,
                -cut.f0,
                {var: coeff for var, coeff in cut.fj.items() if coeff != 0},
            )

            # Re-solve with dual simplex
            ds = DualSimplexSolver()
            dual_result = ds.solve(current)
            result.dual_results.append(dual_result)

            if dual_result.status == "infeasible":
                result.status = "infeasible"
                return result

            current = dual_result.optimal_dict

        result.status = "max_cuts_reached"
        return result
