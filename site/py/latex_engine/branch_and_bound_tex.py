"""LaTeX writer for Branch and Bound solutions."""
from __future__ import annotations
from fractions import Fraction
from math import floor
from typing import Dict, List, Optional, Tuple

from utils.fractions_tableau import SimplexDict, var_index
from utils.problem import LPProblem
from solvers.branch_and_bound import BBResult, BBNode, BranchingConstraint
from latex_engine.common import (
    dict_to_latex, basis_sets_latex, primal_solution_latex, dual_solution_latex,
    frac_to_latex, signed_frac, problem_tabular_latex, make_document,
)
from latex_engine.dual_simplex_tex import (
    _dual_bound_system_latex,
    _dual_dict_from_primal_dict,
    _latex_var,
    _pivot_equation_latex,
    _signed,
    _substitution_latex,
)


def write_branch_and_bound(problem: LPProblem, result: BBResult, title: str = "",
                            var_selection: str = "smallest_index",
                            node_selection: str = "fifo",
                            child_order: str = "down_first") -> str:
    t = title or "Branch-and-Bound Algorithm"
    body = _body(problem, result, var_selection, node_selection, child_order)
    return make_document(t, body)


def _body(problem: LPProblem, result: BBResult,
          var_selection: str = "smallest_index",
          node_selection: str = "fifo",
          child_order: str = "down_first") -> str:
    sections: List[str] = []
    n, m = problem.n_vars, problem.n_constraints
    root_node = next((nd for nd in result.nodes if nd.parent_id is None), result.nodes[0])

    # ---- Problem statement ----
    root_lp = result.root_lp
    root_dict = root_lp.optimal_dict

    sections.append(
        r"\begin{center}" + "\n"
        r"\begin{tcolorbox}[colback=green!7!white,colframe=green!55!black,text width=14cm]" + "\n"
        f"Consider the following ILP problem in {{canonical maximization form}} with "
        f"$n={n}$ integer variable{'s' if n > 1 else ''} and $m={m}$ constraint{'s' if m > 1 else ''}:\n"
        r"\bigskip\begin{center}" + "\n"
        + problem_tabular_latex(problem.c, problem.A, problem.b, n, m, integer=True) + "\n"
        r"\end{center}\bigskip" + "\n"
        "\\noindent and an optimal simplex dictionary of its LP relaxation in standard form:\n"
        r"\bigskip" + "\n"
        + dict_to_latex(root_dict) + "\n"
        r"\end{tcolorbox}\end{center}"
    )

    # ---- Questions ----
    sections.append(_questions_section(var_selection, node_selection, child_order))

    sections.append(r"\clearpage\section*{Solution}")
    sections.append(r"\begin{enumerate}")
    sections.append(r"\item Execution of the Branch-and-Bound Algorithm to solve the ILP problem.")
    sections.append(r"\begin{itemize}")

    # ---- Initialization ----
    root_val = root_lp.optimal_value
    root_sol = root_lp.solution
    root_x_str = ",~~".join(
        f"\\tilde{{x}}_{{{var_index(v)}}}={frac_to_latex(root_sol[v])}"
        for v in sorted(root_sol, key=var_index)
        if var_index(v) <= n
    )

    init_lines = [
        r"\item \red{\textbf{Initialization}}\\",
        "",
        "\\noindent Let us consider LP$_1$ in standard form:",
        r"\medskip",
        _standard_form_latex(problem, []),
        r"\medskip",
        "and its optimal simplex dictionary:",
        r"\medskip",
        dict_to_latex(root_dict),
        r"\medskip",
        f"An optimal solution ${{\\tilde{{\\boldsymbol x}}}}(\\,LP_{{1}}\\,)$ is: ",
        f"$${root_x_str}$$",
        f"the optimal value is:",
        f"$$z(\\,LP_{{1}}\\,) = {frac_to_latex(root_val)}$$",
        "",
        "The optimal solution ${\\tilde{\\boldsymbol x}}(\\,LP_{1}\\,)$ is \\textbf{fractional} "
        "and the $LP_{1}$ problem is \\textbf{feasible}, so the $LP_{1}$ problem is inserted "
        "in the problem list $L$ and the lower bound $LB$ is set to $-\\infty$.\\\\",
        "",
        f"Due to the current Lower Bound $LB$ and Upper Bound $UB$, we have:",
        f"$$ -\\infty ~~\\le~~ z(~ILP~) ~~\\le~~  \\underbrace{{\\left\\lfloor {frac_to_latex(root_val)} \\right\\rfloor}}_"
        f"{{={int(floor(root_val))}}} $$",
    ]
    sections.append("\n".join(init_lines))

    # ---- Iterations ----
    # Group nodes by iteration (nodes extracted at each step)
    # Root is LP_1. The B&B proceeds by extracting LP_1, branching into LP_2/LP_3, etc.
    # We render each pair of child nodes as one iteration.
    lp_counter = [1]  # LP_1 = root
    node_lb_map: Dict[int, Optional[Fraction]] = {
        root_node.node_id: root_node.lp_value if root_node.status == "pruned_integer" else None
    }

    # Build a map: node_id -> BBNode
    node_map: Dict[int, BBNode] = {nd.node_id: nd for nd in result.nodes}

    # Group by parent: iteration = extracting a node and branching
    # root is "iteration 0" (initialization). Each non-root level is one iteration.
    # Nodes processed in the order they appear in result.nodes (skipping root)
    processed_parents = set()
    iteration_idx = 0
    current_lb: Optional[Fraction] = None  # -inf until integer found
    # Track active node LP values: node_id -> lp_val (UB = floor of best active)
    active_vals: Dict[int, Fraction] = {1: root_val}

    for node in result.nodes:
        if node.parent_id is None:
            continue  # root handled above
        if node.parent_id in processed_parents:
            continue
        processed_parents.add(node.parent_id)
        parent = node_map[node.parent_id]
        children = [nd for nd in result.nodes if nd.parent_id == node.parent_id]
        iteration_idx += 1

        # UB before this iteration = floor of best active LP value
        current_ub = int(floor(max(active_vals.values()))) if active_vals else (
            int(current_lb) if current_lb is not None else 0
        )

        # Assign LP numbers to children (preserve solver order = insertion order)
        child_lp_ids = []
        for child in children:
            lp_counter[0] += 1
            child_lp_ids.append(lp_counter[0])

        sections.append(_iteration_section(
            iteration_idx, parent, children, child_lp_ids, n, problem, current_lb, current_ub, node_lb_map
        ))

        # Update cumulative LB/UB after this iteration
        active_vals.pop(parent.node_id, None)
        for child in children:
            if child.status == "pruned_integer" and child.lp_value is not None:
                if current_lb is None or child.lp_value > current_lb:
                    current_lb = child.lp_value
            elif child.status == "active" and child.lp_value is not None:
                active_vals[child.node_id] = child.lp_value

    # ---- Termination ----
    if result.status == "optimal":
        opt_sol = result.solution
        sol_str = ",~~".join(
            f"\\tilde{{x}}_{{{j+1}}}={frac_to_latex(opt_sol.get(f'x_{j+1}', Fraction(0)))}"
            for j in range(n)
        )
        term = [
            r"\item \red{\textbf{Termination}}\\",
            "",
            "\\noindent Since the Lower Bound $LB$ is equal to the Upper Bound $UB$, the ILP problem is solved to optimality.\\\\",
            "",
            f"The optimal value is $z(~ILP~)={frac_to_latex(result.optimal_value)}$ "
            "(the value of the lower bound $LB$) and an optimal solution "
            f"${{\\tilde{{\\boldsymbol x}}}}(\\,ILP\\,)$ is ${sol_str}$ "
            "(the incumbent solution ${{\\bar{{\\boldsymbol x}}}}(ILP)$).",
        ]
        sections.append("\n".join(term))

    sections.append(r"\end{itemize}")


    sections.append(r"\clearpage")

    # ---- B&B Tree ----
    sections.append(r"\item")
    sections.append("This is the \\textbf{Branch-and-Bound Tree} of the previous execution of the \\textbf{Branch-and-Bound Algorithm}:\\\\")
    sections.append(_bb_tree_summary_latex(result, node_lb_map))

    sections.append(r"\end{enumerate}")
    return "\n\n".join(sections)


def _questions_section(var_selection: str = "smallest_index",
                       node_selection: str = "fifo",
                       child_order: str = "down_first") -> str:
    var_rule = {
        "smallest_index": "the smallest-index rule",
        "most_fractional": "the most-fractional rule",
    }.get(var_selection, "the smallest-index rule")
    node_rule = {
        "fifo": "the FIFO rule",
        "lifo": "the LIFO rule",
        "best_bound": "the best-bound rule",
    }.get(node_selection, "the FIFO rule")
    if child_order == "up_first":
        child_text = "solve first the up-branching node and then the down-branching node"
    else:
        child_text = "solve first the down-branching node and then the up-branching node"
    return (
        r"\section*{Questions}" + "\n"
        r"\begin{enumerate}" + "\n"
        r"\item Execute the Branch-and-Bound Algorithm using:" + "\n"
        r"\begin{enumerate}" + "\n"
        f"\\item {var_rule} as branching-variable selection strategy;\n"
        f"\\item {node_rule} as branching-node selection strategy;\n"
        f"\\item {child_text};\n"
        r"\item set the lower bound $LB$ to $-\infty$ (no heuristic algorithm is executed)." + "\n"
        r"\end{enumerate}" + "\n"
        "Solve the LP problems of the branching nodes using the dual simplex algorithm.\\\\\n"
        r"\item Determine and comment the Branch-and-Bound Tree showing the reason why the branching nodes can be pruned." + "\n"
        r"\end{enumerate}"
    )


def _standard_form_latex(problem: LPProblem, branching_constraints: List[BranchingConstraint]) -> str:
    """Build standard form tabular with original constraints + branching constraints.

    Each variable x_k occupies a fixed pair of columns (sign, term) so that
    variables are aligned vertically by index, matching the template layout.
    Layout: col0=max | (sign, term) per variable | rel_op | rhs
    """
    n, m = problem.n_vars, problem.n_constraints
    total_vars = n + m + len(branching_constraints)
    # ncols = 1 (max) + 2*total_vars (sign+term per var) + 1 (relop) + 1 (rhs)
    ncols = 1 + 2 * total_vars + 2
    col_spec = "r" * ncols
    lines = [r"\begin{center}", f"\\begin{{tabular}}{{{col_spec}}}"]

    def make_row(cells_list: list) -> str:
        """Join exactly ncols cells with &."""
        assert len(cells_list) == ncols, f"Expected {ncols} cols, got {len(cells_list)}"
        return "\t&\t".join(cells_list)

    # --- Objective row ---
    cells = [""] * ncols
    cells[0] = "$\\max$"
    first_nonzero = True
    for j in range(n):
        cj = int(problem.c[j])
        sign_col = 1 + 2 * j
        term_col = sign_col + 1
        if cj == 0:
            continue
        if first_nonzero:
            cells[sign_col] = "" if cj > 0 else "$-$"
            first_nonzero = False
        else:
            cells[sign_col] = "$+$" if cj > 0 else "$-$"
        if abs(cj) == 1:
            cells[term_col] = f"\\,\t$x_{{{j+1}}}$"
        else:
            cells[term_col] = f"${abs(cj)}$\t\\,\t$x_{{{j+1}}}$"
    lines.append(make_row(cells) + "\\\\[2ex]")

    # --- Original constraints ---
    for i in range(m):
        cells = [""] * ncols
        first_nonzero = True
        for j in range(n):
            aij = int(problem.A[i][j])
            sign_col = 1 + 2 * j
            term_col = sign_col + 1
            if aij == 0:
                continue
            if first_nonzero:
                cells[sign_col] = "" if aij > 0 else "$-$"
                first_nonzero = False
            else:
                cells[sign_col] = "$+$" if aij > 0 else "$-$"
            if abs(aij) == 1:
                cells[term_col] = f"$x_{{{j+1}}}$"
            else:
                cells[term_col] = f"${abs(aij)}$\t\\,\t$x_{{{j+1}}}$"
        # Slack for this constraint
        slack_sign_col = 1 + 2 * (n + i)
        slack_term_col = slack_sign_col + 1
        cells[slack_sign_col] = "$+$"
        cells[slack_term_col] = f"$x_{{{n + i + 1}}}$"
        # = and rhs
        cells[-2] = "$=$"
        cells[-1] = f"${int(problem.b[i])}$"
        lines.append(make_row(cells) + "\\\\[2ex]")

    # --- Branching constraints ---
    for bc_idx, bc in enumerate(branching_constraints):
        cells = [""] * ncols
        bv_idx = var_index(bc.var)
        sv_idx = var_index(bc.slack_var)
        # The branching variable in its original column
        bv_term_col = 1 + 2 * (bv_idx - 1) + 1  # term column for x_{bv_idx}
        cells[bv_term_col] = f"$x_{{{bv_idx}}}$"
        # The slack variable in its column
        slack_pos = n + m + bc_idx  # 0-based position in total_vars
        slack_sign_col = 1 + 2 * slack_pos
        slack_term_col = slack_sign_col + 1
        cells[slack_sign_col] = "$+$" if bc.direction == "down" else "$-$"
        cells[slack_term_col] = f"$x_{{{sv_idx}}}$"
        cells[-2] = "$=$"
        cells[-1] = f"${bc.bound}$"
        lines.append(make_row(cells) + "\\\\[2ex]")

    # --- Non-negativity row ---
    cells = [""] * ncols
    for j in range(total_vars):
        comma = "," if j < total_vars - 1 else ""
        term_col = 1 + 2 * j + 1
        cells[term_col] = f"$x_{{{j + 1}}}{comma}$"
    cells[-2] = "$\\ge$"
    cells[-1] = "$0$"
    lines.append(make_row(cells) + "\\\\")

    lines.append(r"\end{tabular}")
    lines.append(r"\end{center}")
    return "\n".join(lines)


def _branching_substitution_latex(parent_dict: SimplexDict, bc: BranchingConstraint) -> str:
    """Show the substitution step for a branching constraint."""
    var = bc.var
    v_idx = var_index(var)
    sv_idx = var_index(bc.slack_var)
    rhs_k = parent_dict.rhs[var]
    row_k = parent_dict.rows[var]

    lines = []
    if bc.direction == "down":
        lhs_def = f"x_{{{sv_idx}}} = {bc.bound} - x_{{{v_idx}}}"
    else:
        lhs_def = f"x_{{{sv_idx}}} = x_{{{v_idx}}} - {bc.bound}"


    if bc.direction == "down":
        subst_expr = (f"{bc.bound} - \\left({signed_frac(rhs_k)} "
                      + _nonbasic_terms(row_k, parent_dict) + "\\right)")
    else:
        subst_expr = (f"-{bc.bound} + \\left({signed_frac(rhs_k)} "
                      + _nonbasic_terms(row_k, parent_dict) + "\\right)")

    # Compute result
    if bc.direction == "down":
        new_rhs_val = Fraction(bc.bound) - rhs_k
        new_coeffs = {j: -row_k.get(j, Fraction(0)) for j in parent_dict.nonbasic_vars}
    else:
        new_rhs_val = rhs_k - Fraction(bc.bound)
        new_coeffs = {j: row_k.get(j, Fraction(0)) for j in parent_dict.nonbasic_vars}

    result_terms = [signed_frac(new_rhs_val)]
    for j in parent_dict.sorted_nonbasic():
        c = new_coeffs.get(j, Fraction(0))
        if c == 0:
            continue
        s = "+" if c > 0 else "-"
        result_terms.append(f"{s} {frac_to_latex(abs(c))} x_{{{var_index(j)}}}")

    lines.append(f"For the Branching Constraint we have:")
    lines.append(f"$${lhs_def}$$")
    lines.append(
        "Using the equation of optimal simplex dictionary we can express this Branching Constraint "
        "in function of the non-basic variables. Substituting, we get"
    )
    lines.append(
        f"$$x_{{{sv_idx}}} = {subst_expr}"
        f"\\quad \\quad \\Rightarrow \\quad "
        f"x_{{{sv_idx}}} = {' '.join(result_terms)}$$"
    )
    return "\n".join(lines)


def _nonbasic_terms(row: Dict, d: SimplexDict) -> str:
    parts = []
    for j in d.sorted_nonbasic():
        c = row.get(j, Fraction(0))
        if c == 0:
            continue
        s = "+" if c > 0 else "-"
        parts.append(f"{s} {frac_to_latex(abs(c))} x_{{{var_index(j)}}}")
    return " ".join(parts)


def _primal_only_dual_simplex_step_latex(step) -> str:
    primal_before = step.dict_before
    primal_after = step.dict_after
    dual_before = _dual_dict_from_primal_dict(primal_before)

    leaving_idx = var_index(step.leaving)
    entering_idx = var_index(step.entering)
    dual_entering = f"pi_{leaving_idx}"
    dual_leaving = f"pi_{entering_idx}"
    optimal_after = primal_after.is_primal_feasible()
    primal_label = r"\tilde" if optimal_after else r"\bar"
    dual_label = r"\tilde" if optimal_after else r"\bar"

    lines = [
        f"If we increase the value of ${_latex_var(dual_entering)}$, we can get a better dual solution. We have:",
        _dual_bound_system_latex(dual_before, dual_entering),
        r"\noindent",
        (
            f"By increasing the value of ${_latex_var(dual_entering)}$ to ${_signed(step.pi_value)}$, "
            f"the value of ${_latex_var(dual_leaving)}$ decreases to $0$. Then we have that:"
        ),
        r"\medskip",
        r"\begin{itemize}",
        rf"\item[] ${_latex_var(dual_entering)}$ becomes a dual basic variable and accordingly $x_{{{leaving_idx}}}$ becomes a primal non basic variable",
        rf"\item[] ${_latex_var(dual_leaving)}$ becomes a dual non-basic variable and accordingly $x_{{{entering_idx}}}$ becomes a primal basic variable",
        r"\end{itemize}",
        r"\medskip",
        "We have:",
        _pivot_equation_latex(primal_before, step.entering, step.leaving),
        r"\noindent",
        "Substituting into the other equations of the primal simplex dictionary, we get:",
        _substitution_latex(primal_before, step.entering, step.leaving, primal_after, include_unchanged_rows=True),
        "Accordingly, we now have the following updated primal simplex dictionary:",
        r"\medskip",
        dict_to_latex(primal_after),
        r"\medskip",
        "\\noindent where " + basis_sets_latex(primal_after) + " and",
        r"\begin{itemize}",
        (r"\item the basic {primal optimal solution} is:" if optimal_after else r"\item the basic {primal non-feasible solution} is:"),
        primal_solution_latex(primal_after, primal_label),
        (r"\item the basic {dual optimal solution} is:" if optimal_after else r"\item the basic {dual feasible solution} is:"),
        dual_solution_latex(primal_after, dual_label),
        r"\end{itemize}",
        "",
    ]
    return "\n".join(lines)


def _iteration_section(iter_idx: int, parent: BBNode, children: List[BBNode],
                        child_lp_ids: List[int], n_vars: int, problem: LPProblem,
                        current_lb: Optional[Fraction], current_ub: int,
                        node_lb_map: Dict[int, Optional[Fraction]]) -> str:
    branch_var = children[0].own_constraint.var if children else None
    bv_idx = var_index(branch_var) if branch_var else 0
    parent_dict = parent.extended_dict
    branch_val = parent_dict.rhs[branch_var]
    floor_val = int(floor(branch_val))
    running_lb = current_lb
    node_lb_map.setdefault(parent.node_id, current_lb)

    lines = [
        f"\\item \\red{{\\textbf{{Iteration {iter_idx}}}}}\\\\",
        "",
        f"The $LP_{{{parent.node_id}}}$ problem is extracted and deleted from the problem list $L$.\\\\",
        "",
        f"The branching variable is $x_{{{bv_idx}}}$. The Branching Constraints are:",
        f"$$ x_{{{bv_idx}}} \\le \\underbrace{{\\left\\lfloor {frac_to_latex(branch_val)} \\right\\rfloor}}_{{ = {floor_val}}} "
        f"\\mathrm{{~~~and~~~}} "
        f"x_{{{bv_idx}}} \\ge \\underbrace{{\\left\\lfloor {frac_to_latex(branch_val)} \\right\\rfloor +1}}_{{= {floor_val+1}}} $$",
        "",
        f"Two $LP_{{{child_lp_ids[0] if len(child_lp_ids) > 0 else '?'}}}$ and "
        f"$LP_{{{child_lp_ids[1] if len(child_lp_ids) > 1 else '?'}}}$ problems are created with these Branching Constraints.\\\\",
        "",
        r"\begin{enumerate}",
    ]

    parent_lp_id = parent.node_id
    for child, lp_id in zip(children, child_lp_ids):
        child_lb = running_lb
        if child.status == "pruned_integer" and child.lp_value is not None:
            if child_lb is None or child.lp_value > child_lb:
                child_lb = child.lp_value
        node_lb_map[child.node_id] = child_lb
        lines.append(_child_node_section(child, lp_id, n_vars, problem, parent_lp_id))
        running_lb = child_lb

    lines.append(r"\end{enumerate}")
    lines.append("")
    # One unbreakable block, so the caption never stays alone at the bottom of a page.
    lines.append(r"\noindent\begin{minipage}{\linewidth}")
    lines.append("Portion of the branch-and-bound tree:")
    lines.append(r"\vspace{4mm}")
    lines.append(
        _local_bb_tree_latex(
            parent,
            children,
            problem,
            n_vars,
            parent_lp_id,
            child_lp_ids,
            node_lb_map,
        )
    )
    lines.append(r"\end{minipage}")
    lines.append("")
    lines.append(r"\vspace{5mm}")

    # LB/UB display after this iteration
    # new_lb: update if any child is pruned_integer
    new_lb = running_lb
    # new_ub: floor of best ACTIVE child LP value; if none active, use new_lb
    active_child_vals = [c.lp_value for c in children if c.status == "active" and c.lp_value is not None]
    if active_child_vals:
        new_ub = int(floor(max(active_child_vals)))
    elif new_lb is not None:
        new_ub = int(new_lb)
    else:
        new_ub = current_ub

    lb_str = frac_to_latex(new_lb) if new_lb is not None else r"-\infty"
    ub_inner = frac_to_latex(Fraction(new_ub))
    lines.append("")
    lines.append(
        f"Due to the current Lower Bound $LB$ and Upper Bound $UB$, we have:"
    )
    lines.append(
        f"$$ {lb_str} ~~\\le~~ z(~ILP~) ~~\\le~~ {ub_inner} $$"
    )
    lines.append("")

    return "\n".join(lines)


def _child_node_section(child: BBNode, lp_id: int, n_vars: int, problem: LPProblem,
                         parent_lp_id: int = 0) -> str:
    bc = child.own_constraint
    sv_idx = var_index(bc.slack_var)

    lines = [
        f"\\item Solution of the $LP_{{{lp_id}}}$ problem\\\\",
        "",
        f"\\noindent Let us consider LP$_{{{lp_id}}}$ in standard form:",
        r"\medskip",
        _standard_form_latex_from_node(child, problem),
        r"\medskip",
        _branching_substitution_latex(child.parent_dict, bc),
        "We then add this equation to the previous optimal simplex dictionary and we obtain the following simplex dictionary:",
        r"\medskip",
        dict_to_latex(child.extended_dict) if child.lp_result is None else
        dict_to_latex(child.lp_result.initial_dict),
        r"\medskip",
    ]

    # Pre-solve pruned by bound: no LP was solved
    if child.status == "pruned_bound" and child.lp_result is None:
        lines.append(
            f"\\noindent The branching node is \\underline{{pruned by bound}} because "
            f"the current $LB$ is greater than or equal to the $UB$ of the parent node $LP_{{{parent_lp_id}}}$.\\\\"
        )
        return "\n".join(lines)

    if child.status == "pruned_infeasible":
        lp_init = child.lp_result.initial_dict if child.lp_result else child.extended_dict
        # Show basis sets and primal/dual solutions for the extended dict
        lines += [
            "\\noindent where " + basis_sets_latex(lp_init) + " and",
            r"\begin{itemize}",
            r"\item the basic {primal non-feasible solution} is:",
            primal_solution_latex(lp_init, r"\bar"),
            r"\item the basic {dual feasible solution} is:",
            dual_solution_latex(lp_init, r"\bar"),
            r"\end{itemize}",
            "",
        ]
        # Show dual simplex steps that prove infeasibility
        if child.lp_result and child.lp_result.steps:
            for step_idx, step in enumerate(child.lp_result.steps, 1):
                del step_idx
                lines.append(_primal_only_dual_simplex_step_latex(step))

        lines.append(
            "\\noindent Accordingly, we can increase the value of $\\pi_{" + str(sv_idx) + "}$ without "
            "violating dual feasibility, which implies that the dual problem is \\textbf{unbounded}. "
            f"As a result, the primal problem $LP_{{{lp_id}}}$ is \\textbf{{infeasible}}, "
            f"and the corresponding branching node is \\underline{{pruned by infeasibility}}.\\\\"
        )
        return "\n".join(lines)

    # Non-infeasible: show dual simplex iterations
    lp_init = child.lp_result.initial_dict
    lines += [
        "\\noindent where " + basis_sets_latex(lp_init) + " and",
        r"\begin{itemize}",
        r"\item the basic {primal non-feasible solution} is:",
        primal_solution_latex(lp_init, r"\bar"),
        r"\item the basic {dual feasible solution} is:",
        dual_solution_latex(lp_init, r"\bar"),
        r"\end{itemize}",
        "",
    ]

    for step_idx, step in enumerate(child.lp_result.steps, 1):
        del step_idx
        lines.append(_primal_only_dual_simplex_step_latex(step))

    if not child.lp_result.steps:
        opt_dict = child.lp_result.optimal_dict
        lines += [
            r"\medskip",
            "Accordingly, we now have the following updated primal simplex dictionary:",
            r"\medskip",
            dict_to_latex(opt_dict),
            r"\medskip",
            "\\noindent where " + basis_sets_latex(opt_dict) + " and",
            r"\begin{itemize}",
            r"\item the basic {primal optimal solution} is:",
            primal_solution_latex(opt_dict, r"\tilde"),
            r"\item the basic {dual optimal solution} is:",
            dual_solution_latex(opt_dict, r"\tilde"),
            r"\end{itemize}",
            "",
        ]

    # Solution summary
    sol = child.solution
    x_str = ",~~".join(
        f"\\tilde{{x}}_{{{var_index(v)}}}={frac_to_latex(sol[v])}"
        for v in sorted(sol, key=var_index) if var_index(v) <= n_vars
    )
    lp_val_str = frac_to_latex(child.lp_value)
    lines += [
        f"An optimal solution ${{\\tilde{{\\boldsymbol x}}}}(\\,LP_{{{lp_id}}}\\,)$ is: ",
        f"$${x_str}$$",
        f"the optimal value is:",
        f"$$z(\\,LP_{{{lp_id}}}\\,) = {lp_val_str}$$",
        "",
    ]

    if child.status == "pruned_integer":
        lines.append(
            f"The $LP_{{{lp_id}}}$ problem is \\textbf{{feasible}} and we have $\\lfloor z(LP_{{{lp_id}}}) \\rfloor > LB$. "
            f"The optimal solution is \\textbf{{integer}}, accordingly, the lower bound $LB$ becomes "
            f"${lp_val_str}$ and the incumbent solution becomes ${x_str}$.\\\\",
        )
        lines.append(f"Accordingly, the branching node is \\underline{{pruned by integrality}}.\\\\")
    elif child.status == "pruned_bound":
        lines.append(
            f"\\noindent The branching node is \\underline{{pruned by bound}} because "
            f"the current $LB$ is greater than or equal to the $UB$ of the parent node $LP_{{{parent_lp_id}}}$.\\\\",
        )
    else:
        lines.append(
            f"The $LP_{{{lp_id}}}$ problem is \\textbf{{feasible}} and $\\lfloor z(LP_{{{lp_id}}}) \\rfloor > LB$. "
            f"The optimal solution is \\textbf{{fractional}}, accordingly, the $LP_{{{lp_id}}}$ problem is "
            f"\\textbf{{inserted in the problem list}} $L$.\\\\"
        )

    return "\n".join(lines)


def _standard_form_latex_from_node(child: BBNode, problem: LPProblem) -> str:
    """Build standard form tabular showing original constraints + all branching constraints."""
    return _standard_form_latex(problem, child.branching_constraints)


# ------------------------------------------------------------------ #
# B&B Tree TikZ
# ------------------------------------------------------------------ #

def _local_bb_tree_latex(parent: BBNode, children: List[BBNode], problem: LPProblem,
                         n_vars: int, parent_lp_id: int, child_lp_ids: List[int],
                         node_lb_map: Dict[int, Optional[Fraction]]) -> str:
    lines: List[str] = []
    node_specs = [(parent, parent_lp_id)] + list(zip(children, child_lp_ids))

    for node, lp_id in node_specs:
        macro = f"\\textNode{_lp_label(lp_id)}"
        lines.append(f"\\def{macro}{{")
        lines.append(_detailed_node_content_latex(node, lp_id, problem, n_vars, node_lb_map.get(node.node_id)))
        lines.append("}")

    # Boxes take their natural width; the picture is enlarged up to 1.35x
    # and never wider than 12cm.
    lines.append(r"\tikzset{>=stealth,parent node/.style={rectangle split,rectangle split parts=2,"
                 r"rectangle split part align={center,left},align=left,font=\footnotesize,draw}}")
    lines.append(r"\begin{center}")
    lines.append(r"\resizebox{\ifdim 1.35\width>12cm 12cm\else 1.35\width\fi}{!}{")
    lines.append(r"\begin{tikzpicture}")
    lines.append(f"\\node[parent node](P){{\\textNode{_lp_label(parent_lp_id)}}};")

    for child, lp_id in zip(children, child_lp_ids):
        down = child.own_constraint is not None and child.own_constraint.direction == "down"
        anchor, dx = ("north east", "-3mm") if down else ("north west", "3mm")
        lines.append(
            f"\\node[parent node,anchor={anchor}](N{lp_id}) at ([xshift={dx},yshift=-11mm]P.south)"
            f"{{\\textNode{_lp_label(lp_id)}}};"
        )

    for child, lp_id in zip(children, child_lp_ids):
        bc = child.own_constraint
        if bc is None:
            continue
        bv_idx = var_index(bc.var)
        if bc.direction == "down":
            label = f"$x_{{{bv_idx}}}\\leq {bc.bound}$"
            anchor = "right"
        else:
            label = f"$x_{{{bv_idx}}}\\geq {bc.bound}$"
            anchor = "left"
        lines.append(
            f"\\draw[->](P.south)--+(0,-0.45)-|(N{lp_id})node[{anchor},near end]{{\\scriptsize \\blue{{{label}}}}};"
        )

    lines.append(r"\end{tikzpicture}")
    lines.append(r"}")
    lines.append(r"\end{center}")
    return "\n".join(lines)


def _lp_label(lp_id: int) -> str:
    """Convert LP id to a safe macro suffix (A, B, C, ...)."""
    labels = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    if lp_id <= len(labels):
        return labels[lp_id - 1]
    return f"Node{lp_id}"


def _detailed_node_content_latex(nd: BBNode, lp_id: int, problem: LPProblem,
                                 n_vars: int, display_lb: Optional[Fraction]) -> str:
    lines = []
    lb_str = frac_to_latex(display_lb) if display_lb is not None else r"-\infty"

    # "Node k" over the problem, as one natural-width block (the box grows to fit it;
    # the array mimics the old align*: right-aligned left sides, relations aligned).
    lines.append(r"\begin{tabular}{@{}c@{}}")
    lines.append(f"\\red{{Node ${lp_id}$}}\\\\[2pt]")
    lines.append(r"\def\arraystretch{1.3}$\begin{array}{@{}r@{}l@{}}")
    lines.append(f"\\max \\;\\; {_obj_inline(problem)} & \\\\")
    for i in range(problem.n_constraints):
        row = " + ".join(
            f"{int(problem.A[i][j])}\\, x_{{{j+1}}}"
            for j in range(n_vars) if problem.A[i][j] != 0
        )
        lines.append(f"{row} & {{}}\\le {int(problem.b[i])}\\\\")
    for bc in nd.branching_constraints:
        bv = var_index(bc.var)
        op = "\\le" if bc.direction == "down" else "\\ge"
        lines.append(f"x_{{{bv}}} & {{}}{op} {bc.bound}\\\\")
    if n_vars <= 3:
        var_list = ", ".join(f"x_{{{j+1}}}" for j in range(n_vars))
    else:
        var_list = f"x_1, x_2, \\ldots, x_{{{n_vars}}}"
    lines.append(f"{var_list} & {{}}\\ge 0")
    lines.append(r"\end{array}$")
    lines.append(r"\end{tabular}")
    lines.append(r"\nodepart{two}")

    # Solution / status
    if nd.status == "pruned_infeasible":
        lines.append(r"{\scriptsize \textbf{pruned by infeasibility}}")
    elif nd.status == "pruned_integer":
        sol = nd.solution or {}
        x_str = ",~~".join(
            f"\\tilde{{x}}_{{{j+1}}}={frac_to_latex(sol.get(f'x_{j+1}', Fraction(0)))}"
            for j in range(n_vars)
        )
        lp_val_str = frac_to_latex(nd.lp_value) if nd.lp_value else "?"
        lines.append(f"\\scriptsize ${x_str}$\\\\[1 ex]")
        lines.append(f"{{\\scriptsize $z(LP_{{{lp_id}}})={lp_val_str},~~LB={lb_str}$}}\\\\")
        lines.append(r"\textbf{pruned by integrality}")
    elif nd.status == "pruned_bound":
        if nd.solution and nd.lp_value is not None:
            sol = nd.solution
            x_str = ",~~".join(
                f"\\tilde{{x}}_{{{j+1}}}={frac_to_latex(sol.get(f'x_{j+1}', Fraction(0)))}"
                for j in range(n_vars)
            )
            lines.append(f"\\scriptsize ${x_str}$\\\\[1 ex]")
            lines.append(
                f"{{\\scriptsize $\\left\\lfloor z(LP_{{{lp_id}}})\\right\\rfloor="
                f"\\underbrace{{\\left\\lfloor{frac_to_latex(nd.lp_value)}\\right\\rfloor}}_{{={int(floor(nd.lp_value))}}},~~LB={lb_str}$}}\\\\"
            )
        lines.append(r"\textbf{pruned by bound}")
    else:
        sol = nd.solution or {}
        x_str = ",~~".join(
            f"\\tilde{{x}}_{{{j+1}}}={frac_to_latex(sol.get(f'x_{j+1}', Fraction(0)))}"
            for j in range(n_vars)
        )
        lp_val_str = frac_to_latex(nd.lp_value) if nd.lp_value else "?"
        lines.append(f"\\scriptsize ${x_str}$\\\\[1 ex]")
        if nd.parent_id is None:
            lines.append(f"{{\\scriptsize $z(LP_{{{lp_id}}})={lp_val_str},~~LB={lb_str}$}}")
        else:
            lines.append(
                f"{{\\scriptsize $\\left\\lfloor z(LP_{{{lp_id}}})\\right\\rfloor="
                f"\\underbrace{{\\left\\lfloor{lp_val_str}\\right\\rfloor}}_{{={int(floor(nd.lp_value)) if nd.lp_value is not None else '?'}}},~~LB={lb_str}$}}"
            )

    return "\n".join(lines)


def _summary_node_content_latex(nd: BBNode, lp_id: int,
                                display_lb: Optional[Fraction]) -> str:
    """Lines of one summary-tree box, separated by \\ (the box never wraps them)."""
    lines = [f"\\red{{Node ${lp_id}$}}"]
    if nd.status == "pruned_infeasible":
        lines.append(r"\textbf{infeasible}")
        return "\\\\\n".join(lines)
    if nd.lp_value is not None:
        if nd.status == "pruned_integer":
            lines.append(f"$z(LP_{{{lp_id}}})={frac_to_latex(nd.lp_value)}$")
        else:
            lines.append(f"$\\left\\lfloor z(LP_{{{lp_id}}})\\right\\rfloor={int(floor(nd.lp_value))}$")
    lb_str = frac_to_latex(display_lb) if display_lb is not None else r"-\infty"
    lines.append(f"$LB={lb_str}$")
    if nd.status == "pruned_integer":
        lines.append(r"\textbf{integer}")
    elif nd.status == "pruned_bound":
        lines.append(r"\textbf{pruned}")
    return "\\\\\n".join(lines)


# Summary-tree geometry, in cm before scaling. Boxes grow past _BOX_W when a
# line is longer; _GAP between neighbours leaves room for that.
_BOX_W, _BOX_H, _GAP, _LEVEL = 2.4, 1.6, 0.5, 2.6
_MAX_W, _MAX_H, _MAX_SCALE = 16.0, 19.0, 1.6


def _tree_positions(nodes: List[BBNode]) -> Dict[int, Tuple[float, int]]:
    """Compact tidy layout (Reingold-Tilford style): x in cm, depth in levels.

    Children go left to right (down branch first); each subtree is pushed right
    only as far as needed to keep _GAP between boxes on every level it shares
    with its left siblings, and a parent sits halfway between its outer children.
    """
    children: Dict[int, List[BBNode]] = {nd.node_id: [] for nd in nodes}
    for nd in nodes:
        if nd.parent_id is not None:
            children[nd.parent_id].append(nd)
    for kids in children.values():
        kids.sort(key=lambda k: 0 if k.own_constraint and k.own_constraint.direction == "down" else 1)
    step = _BOX_W + _GAP

    def layout(nd: BBNode):
        """Return ({node_id: (x, depth)} relative to nd, [(min_x, max_x)] per depth)."""
        kids = children[nd.node_id]
        if not kids:
            return {nd.node_id: (0.0, 0)}, [(0.0, 0.0)]
        placed: Dict[int, Tuple[float, int]] = {}
        contour: List[Tuple[float, float]] = []
        offsets: List[float] = []
        for kid in kids:
            sub, sub_contour = layout(kid)
            shift = 0.0
            if contour:
                shift = max(contour[d][1] - sub_contour[d][0] + step
                            for d in range(min(len(contour), len(sub_contour))))
            offsets.append(shift)
            placed.update({k: (x + shift, d + 1) for k, (x, d) in sub.items()})
            for d, (lo, hi) in enumerate(sub_contour):
                if d < len(contour):
                    contour[d] = (min(contour[d][0], lo + shift), max(contour[d][1], hi + shift))
                else:
                    contour.append((lo + shift, hi + shift))
        mid = (offsets[0] + offsets[-1]) / 2
        placed = {k: (x - mid, d) for k, (x, d) in placed.items()}
        placed[nd.node_id] = (0.0, 0)
        return placed, [(0.0, 0.0)] + [(lo - mid, hi - mid) for lo, hi in contour]

    pos: Dict[int, Tuple[float, int]] = {}
    for root in (nd for nd in nodes if nd.parent_id is None):
        pos.update(layout(root)[0])
    return pos


def _bb_tree_summary_latex(result: BBResult,
                           node_lb_map: Dict[int, Optional[Fraction]]) -> str:
    lines: List[str] = []
    lp_id_map = _lp_id_map(result.nodes)
    pos = _tree_positions(result.nodes)

    for nd in result.nodes:
        lp_id = lp_id_map[nd.node_id]
        lines.append(f"\\def\\textSummary{_lp_label(lp_id)}{{")
        lines.append(_summary_node_content_latex(nd, lp_id, node_lb_map.get(nd.node_id)))
        lines.append("}")

    xs = [x for x, _ in pos.values()] or [0.0]
    depth = max((d for _, d in pos.values()), default=0)
    width = max(xs) - min(xs) + _BOX_W
    height = depth * _LEVEL + _BOX_H
    scale = min(_MAX_SCALE, _MAX_W / width, _MAX_H / height)

    lines.append(r"\tikzset{>=stealth,simple node/.style={draw,align=center,font=\scriptsize,"
                 rf"minimum width={_BOX_W}cm,inner sep=4pt,anchor=north}}}}")
    lines.append(r"\begin{center}")
    lines.append(f"\\scalebox{{{scale:.3f}}}{{")
    lines.append(r"\begin{tikzpicture}")
    names = {nd.node_id: f"S{lp_id_map[nd.node_id]}" for nd in result.nodes}
    for nd in result.nodes:
        x, d = pos[nd.node_id]
        lines.append(f"\\node[simple node]({names[nd.node_id]}) at ({x:.2f},{-d * _LEVEL:.2f})"
                     f"{{\\textSummary{_lp_label(lp_id_map[nd.node_id])}}};")

    for nd in result.nodes:
        if nd.parent_id is None or nd.own_constraint is None:
            continue
        bv_idx = var_index(nd.own_constraint.var)
        if nd.own_constraint.direction == "down":
            label = f"$x_{{{bv_idx}}}\\leq {nd.own_constraint.bound}$"
            anchor = "right"
        else:
            label = f"$x_{{{bv_idx}}}\\geq {nd.own_constraint.bound}$"
            anchor = "left"
        lines.append(
            f"\\draw[->]({names[nd.parent_id]}.south)--+(0,-0.45)-|({names[nd.node_id]})"
            f"node[{anchor},near end]{{\\scriptsize \\blue{{{label}}}}};"
        )

    lines.append(r"\end{tikzpicture}")
    lines.append(r"}")
    lines.append(r"\end{center}")
    return "\n".join(lines)


def _lp_id_map(nodes: List[BBNode]) -> Dict[int, int]:
    lp_id_map: Dict[int, int] = {}
    for idx, node in enumerate(nodes, start=1):
        lp_id_map[node.node_id] = idx
    return lp_id_map


def _obj_inline(problem: LPProblem) -> str:
    terms = []
    for j in range(problem.n_vars):
        cj = int(problem.c[j])
        if cj == 0:
            continue
        if abs(cj) == 1:
            terms.append(f"x_{{{j+1}}}")
        else:
            terms.append(f"{cj}\\, x_{{{j+1}}}")
    return " + ".join(terms)
