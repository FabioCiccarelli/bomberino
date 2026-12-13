"""LP/ILP problem data: max c'x  s.t.  Ax <= b, x >= 0, with integer data."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

from utils.fractions_tableau import SimplexDict

# Didactic limits, shared with the web UI.
MIN_VARS, MAX_VARS = 2, 3
MIN_CONSTRAINTS, MAX_CONSTRAINTS = 1, 3


@dataclass
class LPProblem:
    """A MAX problem with <= constraints. Coefficients are plain ints.

    Integer data is required: the exercise statements print the coefficients
    as integers, and Gomory cuts rely on integral slack variables.
    """

    name: str
    n_vars: int
    n_constraints: int
    c: List[int]
    A: List[List[int]]
    b: List[int]

    def validate(self, allow_negative_b: bool = False) -> None:
        if not MIN_VARS <= self.n_vars <= MAX_VARS:
            raise ValueError(f"Use between {MIN_VARS} and {MAX_VARS} variables.")
        if not MIN_CONSTRAINTS <= self.n_constraints <= MAX_CONSTRAINTS:
            raise ValueError(f"Use between {MIN_CONSTRAINTS} and {MAX_CONSTRAINTS} constraints.")
        if len(self.c) != self.n_vars:
            raise ValueError("c must have one coefficient per variable.")
        if len(self.A) != self.n_constraints or any(len(row) != self.n_vars for row in self.A):
            raise ValueError(f"A must be {self.n_constraints}x{self.n_vars}.")
        if len(self.b) != self.n_constraints:
            raise ValueError("b must have one entry per constraint.")
        values = [*self.c, *self.b, *(a for row in self.A for a in row)]
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in values):
            raise ValueError("All coefficients must be integers.")
        if not allow_negative_b and any(v < 0 for v in self.b):
            raise ValueError("All b_i must be >= 0 for the initial dictionary to be primal feasible")

    def to_simplex_dict(self) -> SimplexDict:
        return SimplexDict.from_problem(self.A, self.b, self.c, self.n_vars, self.n_constraints)
