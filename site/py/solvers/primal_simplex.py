from __future__ import annotations
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Dict, List, Literal, Optional, Tuple

from utils.fractions_tableau import SimplexDict, var_index


@dataclass
class PivotStep:
    """One primal simplex pivot."""
    dict_before: SimplexDict
    entering: str
    leaving: str
    ratio: Fraction          # the value x_entering reaches
    dict_after: SimplexDict


@dataclass
class PrimalSolveResult:
    status: Literal["optimal", "unbounded", "infeasible"]
    steps: List[PivotStep] = field(default_factory=list)
    initial_dict: Optional[SimplexDict] = None
    optimal_dict: Optional[SimplexDict] = None
    optimal_value: Optional[Fraction] = None
    solution: Optional[Dict[str, Fraction]] = None
    terminal_dict: Optional[SimplexDict] = None
    unbounded_entering: Optional[str] = None


class PrimalSimplexSolver:
    """
    Solves a max LP using the primal simplex method.
    Requires: primal feasible starting dictionary (all rhs >= 0).
    Entering rule: smallest-index (Bland).
    Leaving rule: minimum ratio test, ties broken by smallest index.
    """

    MAX_ITER = 200

    def solve(self, d: SimplexDict) -> PrimalSolveResult:
        if not d.is_primal_feasible():
            return PrimalSolveResult(status="infeasible", initial_dict=d, terminal_dict=d)

        result = PrimalSolveResult(status="optimal", initial_dict=d, terminal_dict=d)
        current = d

        for _ in range(self.MAX_ITER):
            entering = self._choose_entering(current)
            if entering is None:
                # No positive obj coefficient: optimal
                result.optimal_dict = current
                result.optimal_value = current.obj_val
                result.solution = current.solution()
                result.terminal_dict = current
                return result

            leaving, ratio = self._choose_leaving(current, entering)
            if leaving is None:
                result.status = "unbounded"
                result.terminal_dict = current
                result.unbounded_entering = entering
                return result

            next_d = current.pivot(entering, leaving)
            result.steps.append(PivotStep(
                dict_before=current,
                entering=entering,
                leaving=leaving,
                ratio=ratio,
                dict_after=next_d,
            ))
            current = next_d
            result.terminal_dict = current

        # Max iterations exceeded — treat as cycling/error
        result.status = "unbounded"
        result.terminal_dict = current
        return result

    # ------------------------------------------------------------------ #

    def _choose_entering(self, d: SimplexDict) -> Optional[str]:
        """Bland's rule: smallest index with positive obj coeff."""
        candidates = [v for v in d.nonbasic_vars if d.obj_coeffs.get(v, Fraction(0)) > 0]
        if not candidates:
            return None
        return min(candidates, key=var_index)

    def _choose_leaving(self, d: SimplexDict, entering: str) -> Tuple[Optional[str], Optional[Fraction]]:
        """Minimum ratio test; ties broken by smallest index."""
        min_ratio: Optional[Fraction] = None
        leaving: Optional[str] = None

        for b in d.basic_vars:
            a = d.rows[b].get(entering, Fraction(0))
            if a >= 0:
                continue
            ratio = d.rhs[b] / (-a)
            if min_ratio is None or ratio < min_ratio or (ratio == min_ratio and var_index(b) < var_index(leaving)):
                min_ratio = ratio
                leaving = b

        return leaving, min_ratio
