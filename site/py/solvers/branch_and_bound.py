from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
from fractions import Fraction
from math import floor
from typing import Dict, Deque, List, Literal, Optional

from utils.fractions_tableau import SimplexDict, frac_part, var_index
from solvers.primal_simplex import PrimalSimplexSolver, PrimalSolveResult
from solvers.dual_simplex import DualSimplexSolver, DualSolveResult


@dataclass
class BranchingConstraint:
    """Records one branching constraint added to a node."""
    var: str
    direction: Literal["down", "up"]
    bound: int       # floor value for down, floor+1 for up
    slack_var: str   # new slack variable added


@dataclass
class BBNode:
    node_id: int
    parent_id: Optional[int]
    depth: int
    # Branching constraints accumulated at this node (all, from root to here)
    branching_constraints: List[BranchingConstraint]
    # The branching constraint ADDED at this specific node (None for root)
    own_constraint: Optional[BranchingConstraint]
    # Dict state from parent (before adding own_constraint) — used for LaTeX display
    parent_dict: Optional[SimplexDict]
    # Dict after adding own_constraint (primal-infeasible, dual-feasible input to dual simplex)
    extended_dict: Optional[SimplexDict]
    # Dual simplex result for this node
    lp_result: Optional[DualSolveResult]
    status: Literal["active", "optimal_integer", "pruned_infeasible",
                    "pruned_bound", "pruned_integer"] = "active"
    lp_value: Optional[Fraction] = None
    solution: Optional[Dict[str, Fraction]] = None


@dataclass
class BBResult:
    nodes: List[BBNode] = field(default_factory=list)
    root_lp: Optional[PrimalSolveResult] = None
    incumbent: Optional[BBNode] = None
    optimal_value: Optional[Fraction] = None
    solution: Optional[Dict[str, Fraction]] = None
    n_vars: int = 0
    status: Literal["optimal", "infeasible", "no_solution"] = "no_solution"


class BranchAndBoundSolver:
    """
    Branch and Bound for ILP (max, all <= constraints).
    Default: var_selection='smallest_index', node_selection='fifo'.
    LP subproblems solved with DualSimplexSolver.
    """

    def __init__(
        self,
        var_selection: Literal["smallest_index", "most_fractional"] = "smallest_index",
        node_selection: Literal["fifo", "lifo", "best_bound"] = "fifo",
        child_order: Literal["down_first", "up_first"] = "down_first",
    ):
        self.var_selection = var_selection
        self.node_selection = node_selection
        self.child_order = child_order

    def solve(self, d: SimplexDict, n_vars: int) -> BBResult:
        result = BBResult(n_vars=n_vars)

        # ---- Root: LP relaxation via primal simplex ----
        root_lp = PrimalSimplexSolver().solve(d)
        result.root_lp = root_lp
        if root_lp.status == "infeasible":
            result.status = "infeasible"
            return result
        if root_lp.status == "unbounded":
            result.status = "no_solution"
            return result

        root_dict = root_lp.optimal_dict
        root_node = BBNode(
            node_id=1,
            parent_id=None,
            depth=0,
            branching_constraints=[],
            own_constraint=None,
            parent_dict=None,
            extended_dict=root_dict,
            lp_result=None,
            status="active",
            lp_value=root_lp.optimal_value,
            solution=root_lp.solution,
        )
        result.nodes.append(root_node)

        if root_dict.is_integer_solution(n_vars):
            root_node.status = "pruned_integer"
            result.incumbent = root_node
            result.optimal_value = root_lp.optimal_value
            result.solution = _original_vars(root_lp.solution, n_vars)
            result.status = "optimal"
            return result

        lb: Optional[Fraction] = None  # value of the incumbent (None = no incumbent yet)
        next_id = 1
        queue: Deque[BBNode] = deque([root_node])
        directions = ("up", "down") if self.child_order == "up_first" else ("down", "up")

        while queue:
            node = self._select_node(queue)
            branch_var = self._select_branch_var(node.extended_dict, n_vars)
            if branch_var is None:
                continue
            floor_val = int(floor(node.extended_dict.rhs[branch_var]))
            # A child can never beat floor(parent LP value).
            parent_ub = int(floor(node.lp_value)) if node.lp_value is not None else None

            for direction in directions:
                next_id += 1
                bc = BranchingConstraint(
                    var=branch_var,
                    direction=direction,
                    bound=floor_val if direction == "down" else floor_val + 1,
                    slack_var=f"x_{self._next_var_idx(node.extended_dict)}",
                )
                new_rhs, new_coeffs = self._branching_row(node.extended_dict, branch_var, direction, floor_val)
                ext_dict = node.extended_dict.add_row(bc.slack_var, new_rhs, new_coeffs)
                child = BBNode(
                    node_id=next_id,
                    parent_id=node.node_id,
                    depth=node.depth + 1,
                    branching_constraints=[*node.branching_constraints, bc],
                    own_constraint=bc,
                    parent_dict=node.extended_dict,
                    extended_dict=ext_dict,
                    lp_result=None,
                )
                result.nodes.append(child)

                # Pre-solve pruning: the incumbent already reaches the parent's bound.
                if parent_ub is not None and lb is not None and lb >= parent_ub:
                    child.status = "pruned_bound"
                    child.lp_value = node.lp_value
                    continue

                lp = DualSimplexSolver().solve(ext_dict)
                child.lp_result = lp
                if lp.status == "infeasible":
                    child.status = "pruned_infeasible"
                    continue

                child.lp_value = lp.optimal_value
                child.solution = lp.solution
                child.extended_dict = lp.optimal_dict

                if lb is not None and floor(lp.optimal_value) <= lb:
                    child.status = "pruned_bound"
                elif lp.optimal_dict.is_integer_solution(n_vars):
                    child.status = "pruned_integer"
                    if lb is None or lp.optimal_value > lb:
                        lb = lp.optimal_value
                        result.incumbent = child
                else:
                    queue.append(child)  # still fractional; _select_node applies the strategy

        if result.incumbent is not None:
            result.optimal_value = result.incumbent.lp_value
            result.solution = _original_vars(result.incumbent.solution, n_vars)
            result.status = "optimal"
        else:
            result.status = "infeasible"
        return result

    # ------------------------------------------------------------------ #

    def _select_node(self, queue: Deque[BBNode]) -> BBNode:
        if self.node_selection == "fifo":
            return queue.popleft()
        if self.node_selection == "lifo":
            return queue.pop()
        # best_bound: pop node with highest LP value
        best = max(queue, key=lambda n: n.lp_value)  # queued nodes always have an LP value
        queue.remove(best)
        return best

    def _select_branch_var(self, d: SimplexDict, n_vars: int) -> Optional[str]:
        frac_vars = d.fractional_basic_vars(n_vars)
        if not frac_vars:
            return None
        if self.var_selection == "smallest_index":
            return min(frac_vars, key=var_index)
        # most_fractional
        return max(frac_vars, key=lambda v: min(frac_part(d.rhs[v]), 1 - frac_part(d.rhs[v])))

    def _next_var_idx(self, d: SimplexDict) -> int:
        return max(var_index(v) for v in d.basic_vars + d.nonbasic_vars) + 1

    def _branching_row(
        self,
        d: SimplexDict,
        branch_var: str,
        direction: Literal["down", "up"],
        floor_val: int,
    ):
        """
        Build the new row for the branching slack variable.

        Down (x_k <= floor_val):
            slack = floor_val - x_k
                  = floor_val - (rhs_k + sum_j a_{kj} x_j)
                  = (floor_val - rhs_k) - sum_j a_{kj} x_j
                  = -frac(rhs_k) - sum_j a_{kj} x_j
        Up (x_k >= floor_val+1):
            slack = x_k - (floor_val+1)
                  = (rhs_k + sum_j a_{kj} x_j) - (floor_val+1)
                  = (rhs_k - floor_val - 1) + sum_j a_{kj} x_j
                  = -(1 - frac(rhs_k)) + sum_j a_{kj} x_j
        Both give negative rhs for fractional rhs_k (required for dual simplex).
        """
        rhs_k = d.rhs[branch_var]
        frac_k = frac_part(rhs_k)
        row_k = d.rows[branch_var]

        if direction == "down":
            new_rhs = -frac_k
            new_coeffs = {j: -row_k.get(j, Fraction(0)) for j in d.nonbasic_vars}
        else:
            new_rhs = -(1 - frac_k)
            new_coeffs = {j: row_k.get(j, Fraction(0)) for j in d.nonbasic_vars}

        return new_rhs, new_coeffs


def _original_vars(solution: Dict[str, Fraction], n_vars: int) -> Dict[str, Fraction]:
    return {k: v for k, v in solution.items() if var_index(k) <= n_vars}
