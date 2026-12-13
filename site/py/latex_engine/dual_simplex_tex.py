"""LaTeX writer for Dual Simplex solutions."""
from __future__ import annotations

from fractions import Fraction
from typing import Dict, Iterable, List, Sequence, Tuple

from latex_engine.common import (
    frac_to_latex,
    make_document,
    signed_frac,
)
from solvers.dual_simplex import DualPivotStep, DualSolveResult
from utils.fractions_tableau import SimplexDict, var_index
from utils.problem import LPProblem


def write_dual_simplex(problem: LPProblem, result: DualSolveResult, title: str = "") -> str:
    document_title = title or "Dual simplex algorithm"
    return make_document(document_title, _body(problem, result))


def _body(problem: LPProblem, result: DualSolveResult) -> str:
    initial_primal = problem.to_simplex_dict()
    initial_dual = _dual_dict_from_primal_dict(initial_primal)

    sections: List[str] = [
        _problem_statement_box(problem),
        r"\bigskip",
        _questions_block(),
        r"\clearpage",
        r"\section*{Solution}",
        r"\bigskip",
        r"\begin{itemize}",
        _initialization_section(problem, initial_primal, initial_dual),
    ]

    if result.steps:
        for idx, step in enumerate(result.steps, 1):
            sections.append(_iteration_section(problem, idx, step))
    else:
        sections.append(_no_pivot_section(problem, initial_primal, initial_dual, result.status))

    if result.status == "infeasible" and result.steps:
        last_primal = result.steps[-1].dict_after
        sections.append(_infeasible_section(_dual_dict_from_primal_dict(last_primal)))

    sections.append(r"\end{itemize}")


    return "\n\n".join(sections)


def _problem_statement_box(problem: LPProblem) -> str:
    n = problem.n_vars
    m = problem.n_constraints
    return "\n".join(
        [
            r"\begin{center}",
            r"\begin{tcolorbox}[colback=green!7!white,colframe=green!55!black,text width=14cm]",
            (
                f"Consider the following primal LP problem in {{canonical maximization form}} "
                f"with $n={n}$ variable{'s' if n != 1 else ''} and "
                f"$m={m}$ constraint{'s' if m != 1 else ''}:"
            ),
            r"\bigskip",
            _primal_canonical_table(problem),
            r"\bigskip",
            r"\noindent",
            (
                f"and its dual LP problem in {{canonical minimization form}} with $m={m}$ "
                f"variable{'s' if m != 1 else ''} and $n={n}$ constraint{'s' if n != 1 else ''}:"
            ),
            _dual_canonical_table(problem),
            r"\end{tcolorbox}",
            r"\end{center}",
        ]
    )


def _questions_block() -> str:
    return "\n".join(
        [
            r"\section*{Questions}",
            r"\bigskip",
            r"\begin{enumerate}",
            r"\item[] Solve both LP problems using the dual simplex algorithm and showing at each iteration the dual and primal dictionaries.",
            r"\end{enumerate}",
        ]
    )


def _initialization_section(problem: LPProblem, primal_dict: SimplexDict, dual_dict: SimplexDict) -> str:
    lines = [
        r"\item \red{\textbf{Initialization}}",
        r"\bigskip",
        (
            f"We shift the indices of the original dual variables by $n={problem.n_vars}$ and we add "
            f"$n={problem.n_vars}$ surplus variables in front. We then obtain the following standard maximization form:"
        ),
        _dual_shifted_standard_table(problem),
        r"The dual initial dictionary is:",
        r"\medskip",
        _dict_block_latex(dual_dict, objective_label="-w"),
        r"\medskip",
        r"\noindent where " + _basis_sets_latex(dual_dict) + ". The basic dual feasible solution is:",
        _dual_basic_solution_latex(dual_dict, label=r"\bar"),
        r"\bigskip",
        r"After having added the slack variables to the primal problem, we obtain the following standard form:",
        r"\bigskip",
        _primal_standard_form_table(problem),
        r"The primal initial dictionary is:",
        _dict_block_latex(primal_dict),
        r"where " + _basis_sets_latex(primal_dict) + ". The basic primal non-feasible solution is:",
        _primal_basic_solution_latex(primal_dict, label=r"\bar"),
    ]
    return "\n".join(lines)


def _iteration_section(
    problem_or_idx,
    idx_or_step=None,
    step: DualPivotStep | None = None,
    show_header: bool = True,
) -> str:
    if isinstance(problem_or_idx, LPProblem):
        problem = problem_or_idx
        idx = idx_or_step
    else:
        # Backward-compatible call shape used by cutting planes / branch-and-bound.
        problem = None
        idx = problem_or_idx
        step = idx_or_step

    if step is None or idx is None:
        raise ValueError("_iteration_section requires an iteration index and a dual pivot step")

    primal_before = step.dict_before
    primal_after = step.dict_after
    dual_before = _dual_dict_from_primal_dict(primal_before)
    dual_after = _dual_dict_from_primal_dict(primal_after)

    leaving_idx = var_index(step.leaving)
    entering_idx = var_index(step.entering)
    dual_entering = f"pi_{leaving_idx}"
    dual_leaving = f"pi_{entering_idx}"
    optimal_after = primal_after.is_primal_feasible()

    lines = []
    if show_header:
        lines.extend([
            rf"\item \red{{\textbf{{Iteration {idx}}}}}\\",
            r"\noindent",
        ])
    else:
        lines.append(r"\noindent")

    lines += [
        f"If we increase the value of the variable ${_latex_var(dual_entering)}$, we can get a better dual solution. We have:",
        _dual_bound_system_latex(dual_before, dual_entering),
        (
            f"By increasing the value of ${_latex_var(dual_entering)}$ to "
            f"${_signed(step.pi_value)}$, the value of ${_latex_var(dual_leaving)}$ decreases to $0$. "
            "Then we have that:"
        ),
        r"\begin{itemize}",
        rf"\item[] ${_latex_var(dual_entering)}$ becomes dual basic and, accordingly, ${_latex_var(step.leaving)}$ becomes primal non-basic;",
        rf"\item[] ${_latex_var(dual_leaving)}$ becomes dual non-basic and, accordingly, ${_latex_var(step.entering)}$ becomes primal basic.",
        r"\end{itemize}",
        r"\medskip",
        r"\begin{itemize}",
        r"\item {{For the dual LP problem}}, we have:",
        _pivot_equation_latex(dual_before, dual_entering, dual_leaving, objective_label="-w"),
        r"\noindent Substituting in the other equations of the dual dictionary, we get:",
        _substitution_latex(dual_before, dual_entering, dual_leaving, dual_after, objective_label="-w"),
        (
            r"Accordingly, we now have the following "
            + ("optimal dual dictionary:" if optimal_after else "updated dual dictionary:")
        ),
        r"\medskip",
        _dict_block_latex(dual_after, objective_label="-w"),
        r"\medskip",
        r"\noindent where " + _basis_sets_latex(dual_after) + ". "
        + ("The dual basic optimal solution is:" if optimal_after else "The basic dual feasible solution is:"),
        _dual_basic_solution_latex(dual_after, label=r"\tilde" if optimal_after else r"\bar"),
    ]

    if optimal_after and problem is not None:
        lines.append(_original_dual_solution_latex(problem, dual_after))

    lines += [
        r"\bigskip",
        r"\item {{For the primal LP problem}}, we have:",
        _pivot_equation_latex(primal_before, step.entering, step.leaving),
        r"\noindent Substituting in the other equations of the dictionary, we get:",
        _substitution_latex(primal_before, step.entering, step.leaving, primal_after),
        (
            r"Accordingly, we now have the following "
            + ("optimal primal dictionary:" if optimal_after else "updated primal dictionary:")
        ),
        r"\medskip",
        _dict_block_latex(primal_after),
        r"\bigskip",
        r"where " + _basis_sets_latex(primal_after) + ". "
        + ("The primal basic optimal solution is:" if optimal_after else "The basic primal non-feasible solution is:"),
        _primal_basic_solution_latex(primal_after, label=r"\tilde" if optimal_after else r"\bar"),
        r"\end{itemize}",
    ]
    return "\n".join(lines)


def _no_pivot_section(
    problem: LPProblem,
    primal_dict: SimplexDict,
    dual_dict: SimplexDict,
    status: str,
) -> str:
    if status == "optimal":
        return "\n".join(
            [
                r"\item \red{\textbf{Termination}}\\",
                r"\noindent The primal initial dictionary is already feasible, so no dual-simplex pivot is required.",
                r"\medskip",
                r"The dual initial dictionary is already optimal:",
                _dict_block_latex(dual_dict, objective_label="-w"),
                r"\medskip",
                r"\noindent where " + _basis_sets_latex(dual_dict) + ". The dual basic optimal solution is:",
                _dual_basic_solution_latex(dual_dict, label=r"\tilde"),
                _original_dual_solution_latex(problem, dual_dict),
                r"\bigskip",
                r"The primal initial dictionary is already optimal:",
                _dict_block_latex(primal_dict),
                r"\bigskip",
                r"where " + _basis_sets_latex(primal_dict) + ". The primal basic optimal solution is:",
                _primal_basic_solution_latex(primal_dict, label=r"\tilde"),
            ]
        )

    return _infeasible_section(dual_dict)


def _infeasible_section(dual_dict: SimplexDict) -> str:
    return "\n".join(
        [
            r"\item \red{\textbf{The problem is infeasible.}}\\",
            r"\noindent At the current primal dictionary there is a negative right-hand side, but no admissible dual-simplex entering variable exists.",
            r"\medskip",
            r"The current dual dictionary is:",
            _dict_block_latex(dual_dict, objective_label="-w"),
            r"\medskip",
            r"Hence the dual problem is unbounded and the primal problem is infeasible.",
        ]
    )


def _dual_dict_from_primal_dict(primal_dict: SimplexDict) -> SimplexDict:
    dual_basic = [f"pi_{var_index(var)}" for var in primal_dict.sorted_nonbasic()]
    dual_nonbasic = [f"pi_{var_index(var)}" for var in primal_dict.sorted_basic()]

    rows: Dict[str, Dict[str, Fraction]] = {}
    rhs: Dict[str, Fraction] = {}
    for primal_nonbasic in primal_dict.sorted_nonbasic():
        dual_basic_var = f"pi_{var_index(primal_nonbasic)}"
        rhs[dual_basic_var] = -primal_dict.obj_coeffs.get(primal_nonbasic, Fraction(0))
        row: Dict[str, Fraction] = {}
        for primal_basic in primal_dict.sorted_basic():
            coefficient = -primal_dict.rows[primal_basic].get(primal_nonbasic, Fraction(0))
            if coefficient != 0:
                row[f"pi_{var_index(primal_basic)}"] = coefficient
        rows[dual_basic_var] = row

    dual_obj_coeffs: Dict[str, Fraction] = {}
    for primal_basic in primal_dict.sorted_basic():
        dual_obj_coeffs[f"pi_{var_index(primal_basic)}"] = -primal_dict.rhs[primal_basic]

    return SimplexDict(
        basic_vars=dual_basic,
        nonbasic_vars=dual_nonbasic,
        rows=rows,
        rhs=rhs,
        obj_coeffs=dual_obj_coeffs,
        obj_val=-primal_dict.obj_val,
    )


def _primal_canonical_lines(problem: LPProblem) -> List[str]:
    lines = [r"\max \quad & " + _linear_form(_x_coeff_pairs(problem.c))]
    for idx in range(problem.n_constraints):
        prefix = r"\text{subject to}\quad & " if idx == 0 else "& "
        lines.append(
            prefix
            + _linear_form(_x_coeff_pairs(problem.A[idx]))
            + r" \le "
            + _frac(_to_fraction(problem.b[idx]))
        )
    lines.append("& " + ", ".join(_latex_var(f"x_{j + 1}") for j in range(problem.n_vars)) + r" \ge 0")
    return lines


def _dual_canonical_lines(problem: LPProblem) -> List[str]:
    objective_pairs = [(_to_fraction(problem.b[i]), _latex_var(f"pi_{i + 1}")) for i in range(problem.n_constraints)]
    lines = [r"\min \quad & " + _linear_form(objective_pairs)]
    for j in range(problem.n_vars):
        pairs = [(_to_fraction(problem.A[i][j]), _latex_var(f"pi_{i + 1}")) for i in range(problem.n_constraints)]
        prefix = r"\text{subject to}\quad & " if j == 0 else "& "
        lines.append(prefix + _linear_form(pairs) + r" \ge " + _frac(_to_fraction(problem.c[j])))
    lines.append("& " + ", ".join(_latex_var(f"pi_{i + 1}") for i in range(problem.n_constraints)) + r" \ge 0")
    return lines


def _dual_shifted_standard_lines(problem: LPProblem) -> List[str]:
    n = problem.n_vars
    m = problem.n_constraints
    objective_pairs = [(-_to_fraction(problem.b[i]), _latex_var(f"pi_{n + i + 1}")) for i in range(m)]
    lines = [r"\max \quad & " + _linear_form(objective_pairs)]
    for j in range(n):
        pairs = [(Fraction(-1), _latex_var(f"pi_{j + 1}"))]
        pairs.extend((_to_fraction(problem.A[i][j]), _latex_var(f"pi_{n + i + 1}")) for i in range(m))
        prefix = r"\text{subject to}\quad & " if j == 0 else "& "
        lines.append(prefix + _linear_form(pairs) + r" = " + _frac(_to_fraction(problem.c[j])))
    lines.append("& " + ", ".join(_latex_var(f"pi_{k + 1}") for k in range(n + m)) + r" \ge 0")
    return lines


def _primal_standard_form_lines(problem: LPProblem) -> List[str]:
    lines = [r"\max \quad & " + _linear_form(_x_coeff_pairs(problem.c))]
    for i in range(problem.n_constraints):
        pairs = [(_to_fraction(problem.A[i][j]), _latex_var(f"x_{j + 1}")) for j in range(problem.n_vars)]
        pairs.append((Fraction(1), _latex_var(f"x_{problem.n_vars + i + 1}")))
        prefix = r"\text{subject to}\quad & " if i == 0 else "& "
        lines.append(prefix + _linear_form(pairs) + r" = " + _frac(_to_fraction(problem.b[i])))
    lines.append(
        "& " + ", ".join(_latex_var(f"x_{k + 1}") for k in range(problem.n_vars + problem.n_constraints)) + r" \ge 0"
    )
    return lines


def _dict_block_latex(d: SimplexDict, objective_label: str = "z") -> str:
    order = d.sorted_nonbasic()
    colspec = "r" * (2 + 2 * len(order))
    lines = [r"\begin{equation*}", r"\begin{cases}", rf"\begin{{tabular}}{{{colspec}}}"]
    for basic in d.sorted_basic():
        lines.append(_dict_row_latex(_latex_var(basic), d.rhs[basic], d.rows[basic], order))
    lines.append(_dict_row_latex(objective_label, d.obj_val, d.obj_coeffs, order, last_row=True))
    lines.extend([r"\end{tabular}", r"\end{cases}", r"\end{equation*}"])
    return "\n".join(lines)


def _dual_bound_system_latex(dual_dict: SimplexDict, dual_entering: str) -> str:
    left_lines: List[str] = []
    constraint_lines: List[str] = []
    bound_lines: List[str] = []

    for basic in dual_dict.sorted_basic():
        coefficient = dual_dict.rows[basic].get(dual_entering, Fraction(0))
        if coefficient == 0:
            continue
        rhs = dual_dict.rhs[basic]
        left_lines.append(
            _latex_var(basic)
            + r" &= "
            + _expression_latex(rhs, {dual_entering: coefficient}, [dual_entering])
        )
        constraint_lines.append(
            r"\underbrace{" + _expression_latex(rhs, {dual_entering: coefficient}, [dual_entering]) + r" \ge 0}_{"
            + _latex_var(basic)
            + r" \ge 0}"
        )
        if coefficient < 0:
            bound = rhs / (-coefficient)
            bound_lines.append(_latex_var(dual_entering) + r" &\le " + _signed(bound))
        else:
            bound = -rhs / coefficient
            bound_lines.append(_latex_var(dual_entering) + r" &\ge " + _signed(bound))

    return "\n".join(
        [
            "$$",
            r"\begin{cases}",
            r"\\[2ex]".join(left_lines),
            r"\end{cases}",
            r"\qquad\qquad",
            r"\begin{cases}",
            r"\\[5ex]".join(constraint_lines),
            r"\end{cases}",
            r"\qquad\qquad",
            r"\begin{cases}",
            r"\\[2ex]".join(bound_lines),
            r"\end{cases}",
            "$$",
        ]
    )


def _pivot_equation_latex(
    d_before: SimplexDict,
    entering: str,
    leaving: str,
    objective_label: str = "z",
) -> str:
    del objective_label
    pivot = d_before.rows[leaving][entering]
    new_rhs = -d_before.rhs[leaving] / pivot
    new_coeffs = {
        var: -d_before.rows[leaving].get(var, Fraction(0)) / pivot
        for var in d_before.sorted_nonbasic()
        if var != entering and d_before.rows[leaving].get(var, Fraction(0)) != 0
    }
    new_coeffs[leaving] = Fraction(1, 1) / pivot
    new_order = sorted(list(new_coeffs), key=var_index)
    return (
        "$$ "
        + _latex_var(leaving)
        + " = "
        + _expression_latex(d_before.rhs[leaving], d_before.rows[leaving], d_before.sorted_nonbasic())
        + r" {\rm ~~~~then ~~~~} "
        + _latex_var(entering)
        + " = "
        + _expression_latex(new_rhs, new_coeffs, new_order)
        + ". $$"
    )


def _substitution_latex(
    d_before: SimplexDict,
    entering: str,
    leaving: str,
    d_after: SimplexDict,
    objective_label: str = "z",
    include_unchanged_rows: bool = False,
) -> str:
    pivot_expression = _expression_latex(d_after.rhs[entering], d_after.rows[entering], d_after.sorted_nonbasic())
    lines: List[str] = []

    for basic in d_before.sorted_basic():
        if basic == leaving:
            continue
        coefficient = d_before.rows[basic].get(entering, Fraction(0))
        if coefficient == 0 and not include_unchanged_rows:
            continue
        left = _substitution_identity(
            _latex_var(basic),
            d_before.rhs[basic],
            coefficient,
            pivot_expression,
            d_before.rows[basic],
            d_before.sorted_nonbasic(),
            entering,
            d_after.rhs[basic],
            d_after.rows[basic],
            d_after.sorted_nonbasic(),
        )
        lines.append("$$" + left + "$$")

    objective_coefficient = d_before.obj_coeffs.get(entering, Fraction(0))
    if objective_coefficient != 0:
        lines.append(
            "$$"
            + _substitution_identity(
                objective_label,
                d_before.obj_val,
                objective_coefficient,
                pivot_expression,
                d_before.obj_coeffs,
                d_before.sorted_nonbasic(),
                entering,
                d_after.obj_val,
                d_after.obj_coeffs,
                d_after.sorted_nonbasic(),
            )
            + "$$"
        )

    return "\n".join(lines)


def _substitution_identity(
    lhs: str,
    base_rhs: Fraction,
    pivot_coefficient: Fraction,
    pivot_expression: str,
    coeffs_before: Dict[str, Fraction],
    order_before: Sequence[str],
    entering: str,
    rhs_after: Fraction,
    coeffs_after: Dict[str, Fraction],
    order_after: Sequence[str],
) -> str:
    before_terms = [_signed(base_rhs)]
    if pivot_coefficient != 0:
        before_terms.append(_coefficient_times_expression_latex(pivot_coefficient, pivot_expression))
    for var in order_before:
        if var == entering:
            continue
        coefficient = coeffs_before.get(var, Fraction(0))
        if coefficient == 0:
            continue
        before_terms.append(_signed_term_latex(coefficient, _latex_var(var)))

    return (
        lhs
        + " = "
        + " ".join(before_terms)
        + " = "
        + _expression_latex(rhs_after, coeffs_after, order_after)
    )


def _basis_sets_latex(d: SimplexDict) -> str:
    basic = ",".join(str(var_index(name)) for name in d.sorted_basic())
    nonbasic = ",".join(str(var_index(name)) for name in d.sorted_nonbasic())
    return f"$\\pazocal{{B}}=\\{{{basic}\\}}$ and $\\pazocal{{N}}=\\{{{nonbasic}\\}}$"


def _dual_basic_solution_latex(d: SimplexDict, label: str) -> str:
    solution = d.solution()
    pieces = [
        f"{label} {_latex_var(var)}={_signed(solution[var])}"
        for var in d.sorted_basic()
    ]
    pieces.extend(
        f"{label} {_latex_var(var)}={_signed(solution[var])}"
        for var in d.sorted_nonbasic()
    )
    return (
        "$$\n"
        + ",~~\n".join(pieces)
        + f",\n~~~ -w={_signed(d.obj_val)}, \\quad w={_signed(-d.obj_val)}.\n$$"
    )


def _original_dual_solution_latex(problem: LPProblem, dual_dict: SimplexDict) -> str:
    solution = dual_dict.solution()
    shifted = ", ".join(_latex_var(f"pi_{problem.n_vars + i + 1}") for i in range(problem.n_constraints))
    parts = [
        f"\\tilde{{\\pi}}_{i + 1}={_signed(solution[f'pi_{problem.n_vars + i + 1}'])}"
        for i in range(problem.n_constraints)
    ]
    return "\n".join(
        [
            (
                f"Recalling that the original dual variables are the shifted variables ${shifted}$, "
                "the optimal solution of the original dual LP problem is:"
            ),
            "$$",
            ",~~\n".join(parts)
            + f",\n{{\\rm ~~~and~~~}} z(D(LP))={_signed(-dual_dict.obj_val)}.",
            "$$",
        ]
    )


def _primal_basic_solution_latex(d: SimplexDict, label: str) -> str:
    solution = d.solution()
    pieces = [
        f"{label} {_latex_var(var)}={_signed(solution[var])}"
        for var in d.sorted_basic()
    ]
    pieces.extend(
        f"{label} {_latex_var(var)}={_signed(solution[var])}"
        for var in d.sorted_nonbasic()
    )
    return (
        "$$\n"
        + ",~~\n".join(pieces)
        + f"~~{{\\rm ~~of~value~~~}} {_signed(d.obj_val)}\n$$"
    )


def _aligned_math_block(lines: Sequence[str]) -> str:
    return "\n".join([r"\[", r"\begin{aligned}", *[line + r" \\" for line in lines[:-1]], lines[-1], r"\end{aligned}", r"\]"])


def _expression_latex(rhs: Fraction, coeffs: Dict[str, Fraction], order: Iterable[str]) -> str:
    pieces = [_signed(rhs)]
    for var in order:
        coefficient = coeffs.get(var, Fraction(0))
        if coefficient == 0:
            continue
        pieces.append(_signed_term_latex(coefficient, _latex_var(var)))
    return " ".join(pieces)


def _signed_term_latex(coefficient: Fraction, variable_latex: str) -> str:
    sign = "+" if coefficient > 0 else "-"
    abs_coeff = abs(coefficient)
    if abs_coeff == 1:
        return f"{sign} {variable_latex}"
    return f"{sign} {_frac(abs_coeff)} \\, {variable_latex}"


def _coefficient_times_expression_latex(coefficient: Fraction, expression: str) -> str:
    if coefficient == 1:
        return r"+ \left( " + expression + r" \right)"
    if coefficient == -1:
        return r"- \left( " + expression + r" \right)"
    sign = "+" if coefficient > 0 else "-"
    return sign + " " + _frac(abs(coefficient)) + r" \left( " + expression + r" \right)"


def _linear_form(terms: Sequence[Tuple[Fraction, str]]) -> str:
    pieces: List[str] = []
    for coefficient, variable_latex in terms:
        if coefficient == 0:
            continue
        abs_coeff = abs(coefficient)
        if abs_coeff == 1:
            term = variable_latex
        else:
            term = _frac(abs_coeff) + r"\, " + variable_latex
        if not pieces:
            pieces.append(("- " if coefficient < 0 else "") + term)
        else:
            pieces.append((" - " if coefficient < 0 else " + ") + term)
    return "".join(pieces) if pieces else "0"


def _x_coeff_pairs(values) -> List[Tuple[Fraction, str]]:
    return [(_to_fraction(values[j]), _latex_var(f"x_{j + 1}")) for j in range(len(values))]


def _primal_canonical_table(problem: LPProblem) -> str:
    variable_order = [f"x_{j + 1}" for j in range(problem.n_vars)]
    objective = {name: _to_fraction(problem.c[j]) for j, name in enumerate(variable_order)}
    constraints = [
        (
            {name: _to_fraction(problem.A[i][j]) for j, name in enumerate(variable_order)},
            r"\le",
            _to_fraction(problem.b[i]),
        )
        for i in range(problem.n_constraints)
    ]
    return _lp_table_latex(r"$\max$", variable_order, objective, constraints)


def _dual_canonical_table(problem: LPProblem) -> str:
    variable_order = [f"pi_{i + 1}" for i in range(problem.n_constraints)]
    objective = {name: _to_fraction(problem.b[i]) for i, name in enumerate(variable_order)}
    constraints = []
    for j in range(problem.n_vars):
        constraints.append(
            (
                {name: _to_fraction(problem.A[i][j]) for i, name in enumerate(variable_order)},
                r"\ge",
                _to_fraction(problem.c[j]),
            )
        )
    return _lp_table_latex(r"$\min$", variable_order, objective, constraints)


def _dual_shifted_standard_table(problem: LPProblem) -> str:
    n = problem.n_vars
    m = problem.n_constraints
    variable_order = [f"pi_{k + 1}" for k in range(n + m)]
    objective = {f"pi_{n + i + 1}": -_to_fraction(problem.b[i]) for i in range(m)}
    constraints = []
    for j in range(n):
        coeffs = {f"pi_{j + 1}": Fraction(-1)}
        coeffs.update({f"pi_{n + i + 1}": _to_fraction(problem.A[i][j]) for i in range(m)})
        constraints.append((coeffs, "=", _to_fraction(problem.c[j])))
    return _lp_table_latex(r"$\max$", variable_order, objective, constraints)


def _primal_standard_form_table(problem: LPProblem) -> str:
    n = problem.n_vars
    m = problem.n_constraints
    variable_order = [f"x_{k + 1}" for k in range(n + m)]
    objective = {f"x_{j + 1}": _to_fraction(problem.c[j]) for j in range(n)}
    constraints = []
    for i in range(m):
        coeffs = {f"x_{j + 1}": _to_fraction(problem.A[i][j]) for j in range(n)}
        coeffs[f"x_{n + i + 1}"] = Fraction(1)
        constraints.append((coeffs, "=", _to_fraction(problem.b[i])))
    return _lp_table_latex(r"$\max$", variable_order, objective, constraints)


def _lp_table_latex(
    sense_cell: str,
    variable_order: Sequence[str],
    objective: Dict[str, Fraction],
    constraints: Sequence[Tuple[Dict[str, Fraction], str, Fraction]],
) -> str:
    colspec = "r" * (1 + 2 * len(variable_order) + 2)
    lines = [r"\begin{center}", rf"\begin{{tabular}}{{{colspec}}}"]
    lines.append(_lp_table_row(sense_cell, variable_order, objective))
    for coeffs, relation, rhs in constraints:
        lines.append(_lp_table_row("", variable_order, coeffs, relation, rhs))
    lines.append(_lp_nonnegativity_row(variable_order))
    lines.extend([r"\end{tabular}", r"\end{center}"])
    return "\n".join(lines)


def _lp_table_row(
    label_cell: str,
    variable_order: Sequence[str],
    coeffs: Dict[str, Fraction],
    relation: str | None = None,
    rhs: Fraction | None = None,
) -> str:
    parts = [label_cell]
    first_nonzero = True
    for var in variable_order:
        sign_cell, term_cell = _lp_coefficient_cells(coeffs.get(var, Fraction(0)), var, first_nonzero)
        parts.extend([sign_cell, term_cell])
        if coeffs.get(var, Fraction(0)) != 0:
            first_nonzero = False

    if relation is None:
        parts.extend(["", ""])
    else:
        relation_cell = relation if relation.startswith("$") else f"${relation}$"
        parts.extend([relation_cell, f"${_signed(rhs)}$"])

    return "\t&\t".join(parts) + r"\\[1.5ex]"


def _lp_nonnegativity_row(variable_order: Sequence[str]) -> str:
    parts = [""]
    for idx, var in enumerate(variable_order):
        suffix = "," if idx < len(variable_order) - 1 else ""
        parts.extend(["", f"${_latex_var(var)}{suffix}$"])
    parts.extend([r"$\ge$", r"$0$"])
    return "\t&\t".join(parts) + r"\\"


def _lp_coefficient_cells(coefficient: Fraction, var: str, first_nonzero: bool) -> Tuple[str, str]:
    if coefficient == 0:
        return "", ""

    sign_cell = "" if first_nonzero and coefficient > 0 else (r"$+$" if coefficient > 0 else r"$-$")
    abs_coeff = abs(coefficient)
    if abs_coeff == 1:
        term_cell = f"$\\, {_latex_var(var)}$"
    else:
        term_cell = f"${_frac(abs_coeff)}\\, {_latex_var(var)}$"
    return sign_cell, term_cell


def _dict_row_latex(
    lhs: str,
    rhs: Fraction,
    coeffs: Dict[str, Fraction],
    order: Sequence[str],
    last_row: bool = False,
) -> str:
    parts = [f"${lhs}=$", f"${_signed(rhs)}$"]
    for var in order:
        coefficient = coeffs.get(var, Fraction(0))
        if coefficient == 0:
            parts.extend(["", ""])
            continue
        sign_cell = r"$+$" if coefficient > 0 else r"$-$"
        abs_coeff = abs(coefficient)
        if abs_coeff == 1:
            term_cell = f"$\\, {_latex_var(var)}$"
        else:
            term_cell = f"${_frac(abs_coeff)}\\, {_latex_var(var)}$"
        parts.extend([sign_cell, term_cell])
    row = "\t&\t".join(parts)
    if not last_row:
        row += r"\\[2ex]"
    return row


def _latex_var(name: str) -> str:
    prefix, index = name.split("_")
    if prefix == "pi":
        return rf"\pi_{{{index}}}"
    return rf"{prefix}_{{{index}}}"


def _to_fraction(value) -> Fraction:
    if isinstance(value, Fraction):
        return value
    return Fraction(value).limit_denominator(10**9)


def _frac(value: Fraction) -> str:
    return frac_to_latex(value, display=False)


def _signed(value: Fraction) -> str:
    return signed_frac(value, display=False)