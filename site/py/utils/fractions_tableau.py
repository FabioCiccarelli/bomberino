from __future__ import annotations
from fractions import Fraction
from dataclasses import dataclass
from math import floor
from typing import Dict, List


def frac_part(x: Fraction) -> Fraction:
    """Return fractional part of x in [0,1)."""
    return x - Fraction(floor(x))


def var_index(name: str) -> int:
    """Extract integer index from variable name like 'x_3' -> 3."""
    return int(name.split("_")[1])


@dataclass
class SimplexDict:
    """
    Immutable simplex dictionary in the form:
        x_B[i] = rhs[i] + sum_j( coeff[i][j] * x_N[j] )
        z       = obj_val + sum_j( obj_coeffs[j] * x_N[j] )

    All values are Fraction for exact arithmetic.
    """

    basic_vars: List[str]
    nonbasic_vars: List[str]
    # rows[basic_var][nonbasic_var] = coefficient (Fraction)
    rows: Dict[str, Dict[str, Fraction]]
    rhs: Dict[str, Fraction]
    obj_coeffs: Dict[str, Fraction]
    obj_val: Fraction

    # ------------------------------------------------------------------ #
    # Construction
    # ------------------------------------------------------------------ #

    @classmethod
    def from_problem(cls, A, b, c, n_vars: int, n_constraints: int) -> "SimplexDict":
        """Build the initial dictionary for max c'x s.t. Ax <= b, x >= 0."""
        basic = [f"x_{n_vars + i + 1}" for i in range(n_constraints)]
        nonbasic = [f"x_{j + 1}" for j in range(n_vars)]
        return cls(
            basic_vars=basic,
            nonbasic_vars=nonbasic,
            rows={basic[i]: {nonbasic[j]: -Fraction(A[i][j]) for j in range(n_vars)}
                  for i in range(n_constraints)},
            rhs={basic[i]: Fraction(b[i]) for i in range(n_constraints)},
            obj_coeffs={nonbasic[j]: Fraction(c[j]) for j in range(n_vars)},
            obj_val=Fraction(0),
        )

    def copy(self) -> "SimplexDict":
        return SimplexDict(
            basic_vars=list(self.basic_vars),
            nonbasic_vars=list(self.nonbasic_vars),
            rows={b: dict(row) for b, row in self.rows.items()},
            rhs=dict(self.rhs),
            obj_coeffs=dict(self.obj_coeffs),
            obj_val=self.obj_val,
        )

    # ------------------------------------------------------------------ #
    # Queries
    # ------------------------------------------------------------------ #

    def is_primal_feasible(self) -> bool:
        return all(self.rhs[b] >= 0 for b in self.basic_vars)

    def is_dual_feasible(self) -> bool:
        return all(self.obj_coeffs.get(v, Fraction(0)) <= 0 for v in self.nonbasic_vars)

    def is_optimal(self) -> bool:
        return self.is_primal_feasible() and self.is_dual_feasible()

    def is_integer_solution(self, original_n: int) -> bool:
        """Check if all original (non-slack) basic variables have integer values."""
        for b in self.basic_vars:
            idx = var_index(b)
            if idx <= original_n and self.rhs[b].denominator != 1:
                return False
        return True

    def fractional_basic_vars(self, original_n: int) -> List[str]:
        return [
            b for b in self.basic_vars
            if var_index(b) <= original_n and self.rhs[b].denominator != 1
        ]

    def solution(self) -> Dict[str, Fraction]:
        sol = {v: Fraction(0) for v in self.nonbasic_vars}
        for b in self.basic_vars:
            sol[b] = self.rhs[b]
        return sol

    # ------------------------------------------------------------------ #
    # Pivot
    # ------------------------------------------------------------------ #

    def pivot(self, entering: str, leaving: str) -> "SimplexDict":
        """Return a new SimplexDict after one pivot operation."""
        a_LE = self.rows[leaving][entering]  # pivot element

        new_basic = [entering if v == leaving else v for v in self.basic_vars]
        new_nonbasic = [leaving if v == entering else v for v in self.nonbasic_vars]

        # Build new row for entering variable
        new_rhs_E = -self.rhs[leaving] / a_LE
        new_row_E: Dict[str, Fraction] = {}
        for j in self.nonbasic_vars:
            if j == entering:
                continue
            new_row_E[j] = -self.rows[leaving].get(j, Fraction(0)) / a_LE
        new_row_E[leaving] = Fraction(1) / a_LE

        # Update all other basic rows
        new_rows: Dict[str, Dict[str, Fraction]] = {}
        new_rhs: Dict[str, Fraction] = {}
        for b in self.basic_vars:
            if b == leaving:
                continue
            a_BE = self.rows[b].get(entering, Fraction(0))
            new_rhs[b] = self.rhs[b] + a_BE * new_rhs_E
            row: Dict[str, Fraction] = {}
            for j in self.nonbasic_vars:
                if j == entering:
                    continue
                row[j] = self.rows[b].get(j, Fraction(0)) + a_BE * new_row_E.get(j, Fraction(0))
            row[leaving] = a_BE * new_row_E[leaving]
            new_rows[b] = row

        new_rows[entering] = new_row_E
        new_rhs[entering] = new_rhs_E

        # Update objective
        c_E = self.obj_coeffs.get(entering, Fraction(0))
        new_obj_val = self.obj_val + c_E * new_rhs_E
        new_obj_coeffs: Dict[str, Fraction] = {}
        for j in self.nonbasic_vars:
            if j == entering:
                continue
            new_obj_coeffs[j] = self.obj_coeffs.get(j, Fraction(0)) + c_E * new_row_E.get(j, Fraction(0))
        new_obj_coeffs[leaving] = c_E * new_row_E[leaving]

        return SimplexDict(
            basic_vars=new_basic,
            nonbasic_vars=new_nonbasic,
            rows=new_rows,
            rhs=new_rhs,
            obj_coeffs=new_obj_coeffs,
            obj_val=new_obj_val,
        )

    # ------------------------------------------------------------------ #
    # Add branching / Gomory row
    # ------------------------------------------------------------------ #

    def add_row(self, new_var: str, new_rhs: Fraction, coeffs: Dict[str, Fraction]) -> "SimplexDict":
        """Add a new basic variable row (for branching or Gomory cuts)."""
        d = self.copy()
        d.basic_vars.append(new_var)
        d.rhs[new_var] = new_rhs
        d.rows[new_var] = {k: v for k, v in coeffs.items() if k in self.nonbasic_vars}
        d.obj_coeffs.setdefault(new_var, Fraction(0))
        return d

    # ------------------------------------------------------------------ #
    # Sorted display helpers
    # ------------------------------------------------------------------ #

    def sorted_basic(self) -> List[str]:
        """Basic vars sorted by index, with z-analogues last."""
        return sorted(self.basic_vars, key=lambda v: var_index(v))

    def sorted_nonbasic(self) -> List[str]:
        return sorted(self.nonbasic_vars, key=lambda v: var_index(v))
