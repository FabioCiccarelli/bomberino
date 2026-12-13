from __future__ import annotations
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Dict, List, Literal, Optional, Tuple

from utils.fractions_tableau import SimplexDict, var_index


@dataclass
class DualPivotStep:
    """One dual simplex pivot with full exposition data for LaTeX."""
    dict_before: SimplexDict
    leaving: str               # most-negative basic variable
    # For each nonbasic var j: bound on pi_leaving = obj_j / row[leaving][j]
    # only those with row[leaving][j] > 0
    bounds: List[Tuple[str, Fraction, Fraction]]  # (var, obj_coeff, bound)
    entering: str
    pi_value: Fraction         # value pi_leaving is increased to
    dict_after: SimplexDict


@dataclass
class DualSolveResult:
    status: Literal["optimal", "infeasible"]
    steps: List[DualPivotStep] = field(default_factory=list)
    initial_dict: Optional[SimplexDict] = None
    optimal_dict: Optional[SimplexDict] = None
    optimal_value: Optional[Fraction] = None
    solution: Optional[Dict[str, Fraction]] = None


class DualSimplexSolver:
    """
    Solves using dual simplex.
    Requires: dual feasible starting dictionary (obj coeffs <= 0).
    Leaving rule: most negative RHS.
    Entering rule: minimum ratio of |obj_coeff| / row_coeff for positive row coefficients.
    """

    MAX_ITER = 200

    def solve(self, d: SimplexDict) -> DualSolveResult:
        result = DualSolveResult(status="optimal", initial_dict=d)
        current = d

        for _ in range(self.MAX_ITER):
            leaving = self._choose_leaving(current)
            if leaving is None:
                # All rhs >= 0: primal feasible and dual feasible => optimal
                result.optimal_dict = current
                result.optimal_value = current.obj_val
                result.solution = current.solution()
                return result

            entering, pi_value, bounds = self._choose_entering(current, leaving)
            if entering is None:
                # No positive row coefficient => primal infeasible
                result.status = "infeasible"
                result.optimal_dict = current
                return result

            next_d = current.pivot(entering, leaving)
            result.steps.append(DualPivotStep(
                dict_before=current,
                leaving=leaving,
                bounds=bounds,
                entering=entering,
                pi_value=pi_value,
                dict_after=next_d,
            ))
            current = next_d

        result.status = "infeasible"
        return result

    # ------------------------------------------------------------------ #

    def _choose_leaving(self, d: SimplexDict) -> Optional[str]:
        """Most negative RHS; ties broken by smallest index."""
        neg = [b for b in d.basic_vars if d.rhs[b] < 0]
        if not neg:
            return None
        return min(neg, key=lambda b: (d.rhs[b], var_index(b)))

    def _choose_entering(
        self, d: SimplexDict, leaving: str
    ) -> Tuple[Optional[str], Optional[Fraction], List[Tuple[str, Fraction, Fraction]]]:
        """
        For leaving variable L with row: x_L = rhs_L + sum_j a_{Lj} x_j
        We increase pi_L. For dual feasibility:
            pi_j_new = pi_j_old - a_{Lj} * pi_L >= 0
        where pi_j_old = -obj_coeffs[j] >= 0.
        Upper bound when a_{Lj} > 0: pi_L <= pi_j_old / a_{Lj}
        Entering = argmin bound, i.e., most restricting.
        """
        bounds: List[Tuple[str, Fraction, Fraction]] = []
        for j in d.sorted_nonbasic():
            a_Lj = d.rows[leaving].get(j, Fraction(0))
            if a_Lj <= 0:
                continue
            pi_j = -d.obj_coeffs.get(j, Fraction(0))  # >= 0 by dual feasibility
            bound = pi_j / a_Lj
            bounds.append((j, pi_j, bound))

        if not bounds:
            return None, None, []

        min_bound = min(b[2] for b in bounds)
        # Entering = smallest-index among those achieving the minimum bound
        candidates = [b[0] for b in bounds if b[2] == min_bound]
        entering = min(candidates, key=var_index)
        return entering, min_bound, bounds
