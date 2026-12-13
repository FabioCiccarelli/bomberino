"""LaTeX writer for Primal Simplex solutions."""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
from typing import List

from utils.fractions_tableau import SimplexDict, var_index
from utils.problem import LPProblem
from solvers.primal_simplex import PrimalSolveResult, PivotStep
from latex_engine.common import (
    dict_to_latex, basis_sets_latex, primal_solution_latex,
    frac_to_latex, signed_frac, problem_tabular_latex, make_document,
)


def write_primal_simplex(problem: LPProblem, result: PrimalSolveResult, title: str = "") -> str:
    t = title or "Primal Simplex Algorithm"
    body = _body(problem, result)
    return make_document(t, body)


def _body(problem: LPProblem, result: PrimalSolveResult) -> str:
    sections: List[str] = []

    # ---- Problem statement ----
    n, m = problem.n_vars, problem.n_constraints
    sections.append(
        r"\begin{center}" + "\n"
        r"\begin{tcolorbox}[colback=green!7!white,colframe=green!55!black,text width=14cm]" + "\n"
        f"Consider the following LP problem in {{canonical maximization form}} with $n={n}$ "
        f"variable{'s' if n > 1 else ''} and $m={m}$ constraint{'s' if m > 1 else ''}:\n"
        r"\bigskip" + "\n"
        r"\begin{center}" + "\n"
        + problem_tabular_latex(problem.c, problem.A, problem.b, n, m, integer=False) + "\n"
        r"\end{center}" + "\n"
        r"\bigskip" + "\n"
        r"\noindent By introducing the slack variable" + ("s" if m > 1 else "") +
        ", we get the following starting dictionary:\n"
        r"\medskip" + "\n"
        + dict_to_latex(result.initial_dict) + "\n"
        r"\medskip" + "\n"
        r"\noindent The associated feasible solution is:" + "\n"
        + primal_solution_latex(result.initial_dict, r"\bar") + "\n"
        r"\end{tcolorbox}" + "\n"
        r"\end{center}"
    )

    sections.append(_questions_section())
    sections.append(r"\clearpage")
    sections.append(r"\section*{Solution}" + "\n" + r"\bigskip")
    sections.append(r"\begin{itemize}")

    # ---- Initialization ----
    d0 = result.initial_dict
    init_lines = [
        r"\item \red{\textbf{Initialization}}",
        r"\noindent Consider the starting dictionary:",
        r"\medskip",
        dict_to_latex(d0),
        r"\medskip",
        r"\noindent where " + basis_sets_latex(d0) + ". The basic feasible solution is:",
        primal_solution_latex(d0, r"\bar"),
    ]
    sections.append("\n".join(init_lines))

    # ---- Iterations ----
    for idx, step in enumerate(result.steps, 1):
        is_final = result.status == "optimal" and idx == len(result.steps)
        sections.append(_iteration_section(idx, step, is_final=is_final))

    # ---- Termination ----
    if result.status == "optimal" and not result.steps:
        sections.append(_optimal_termination_section(result.optimal_dict))
    elif result.status == "unbounded":
        sections.append(_unbounded_section(result))

    sections.append(r"\end{itemize}")


    return "\n\n".join(sections)


@dataclass(frozen=True)
class _EnteringConstraint:
    basic_var: str
    rhs: Fraction
    coeff: Fraction
    bound: Fraction
    is_upper_bound: bool


def _questions_section() -> str:
    return "\n".join(
        [
            r"\bigskip\bigskip",
            r"\section*{Questions}",
            r"\bigskip",
            r"\begin{enumerate}",
            r"\item[] Execute the simplex algorithm to find an optimal solution of this LP problem.",
            r"\end{enumerate}",
        ]
    )


def _optimal_termination_section(opt: SimplexDict) -> str:
    return "\n".join(
        [
            r"\item \red{\textbf{Termination}}\\",
            r"\noindent All objective coefficients are non-positive: the current solution is already optimal.",
            r"\medskip",
            dict_to_latex(opt),
            r"\medskip",
            r"\noindent where " + basis_sets_latex(opt) + ". The basic optimal solution is:",
            primal_solution_latex(opt, r"\tilde"),
        ]
    )


def _unbounded_section(result: PrimalSolveResult) -> str:
    if result.terminal_dict is None or result.unbounded_entering is None:
        return r"\item \red{\textbf{The problem is \textbf{unbounded}.}}"

    current = result.terminal_dict
    entering = result.unbounded_entering
    e_idx = var_index(entering)
    system_latex, _, _ = _increase_system_latex(current, entering)

    return "\n".join(
        [
            rf"\item \red{{\textbf{{Iteration {len(result.steps) + 1}}}}}\\",
            rf"\noindent If we increase the value of the variable $x_{{{e_idx}}}$, we can get a better solution. We have:",
            system_latex,
            rf"All the previous inequalities provide no upper bound on $x_{{{e_idx}}}$, so its value can be increased indefinitely.",
            r"Therefore, the LP problem is \textbf{unbounded}.",
        ]
    )


def _iteration_section(idx: int, step: PivotStep, is_final: bool = False) -> str:
    d = step.dict_before
    entering = step.entering
    leaving = step.leaving
    ratio = step.ratio
    e_idx = var_index(entering)
    l_idx = var_index(leaving)
    system_latex, _, _ = _increase_system_latex(d, entering)
    ratio_str = frac_to_latex(ratio)

    dictionary_intro = (
        r"\bigskip\noindent Accordingly, we obtained an optimal solution (no further improvement is possible) and this is an optimal dictionary:"
        if is_final
        else r"\bigskip\noindent Accordingly, we now have the following dictionary:"
    )
    solution_intro = (
        r"\noindent where " + basis_sets_latex(step.dict_after) + ". The basic optimal solution is:"
        if is_final
        else r"\noindent where " + basis_sets_latex(step.dict_after) + ". The current basic feasible solution is:"
    )
    solution_label = r"\tilde" if is_final else r"\bar"

    lines = [
        f"\\item \\red{{\\textbf{{Iteration {idx}}}}}\\\\",
        "",
        f"\\noindent If we increase the value of the variable $x_{{{e_idx}}}$, we can get a better solution. We have:",
        system_latex,
        f"By increasing the value of $x_{{{e_idx}}}$ to ${ratio_str}$, the value of $x_{{{l_idx}}}$ decreases to 0.",
        "",
        "Then, we have that:",
        r"\begin{itemize}",
        f"\\item[] $x_{{{e_idx}}}$ becomes basic and accordingly $x_{{{l_idx}}}$ becomes non-basic",
        r"\end{itemize}",
        "",
        "We have:",
        _pivot_equation_latex(d, entering, leaving),
        "",
        r"\noindent Substituting in the other equations of the dictionary, we get:",
        _substitution_latex(step),
        "",
        dictionary_intro,
        r"\medskip",
        dict_to_latex(step.dict_after),
        r"\medskip",
        solution_intro,
        primal_solution_latex(step.dict_after, solution_label),
    ]
    return "\n".join(lines)


def _increase_system_latex(d: SimplexDict, entering: str) -> tuple[str, list[_EnteringConstraint], list[_EnteringConstraint]]:
    constraints = _entering_constraints(d, entering)
    displayed_constraints = constraints or _zero_entering_constraints(d, entering)

    equation_rows = [
        _constraint_equation_row(constraint, entering)
        for constraint in displayed_constraints
    ]
    inequality_rows = [
        _constraint_inequality_row(constraint, entering)
        for constraint in displayed_constraints
    ]
    bound_rows = [
        _constraint_bound_row(constraint, entering)
        for constraint in displayed_constraints
    ]

    system = [
        "$$",
        r" \begin{cases}",
        r" \\[2 ex] ".join(equation_rows),
        r" \end{cases}",
        r"\qquad\qquad",
        r" \begin{cases}",
        r" \\[2 ex] ".join(inequality_rows),
        r" \end{cases}",
        r"\qquad\qquad",
        r" \begin{cases}",
        r" \\[2 ex] ".join(bound_rows),
        r" \end{cases}",
        "$$",
    ]
    upper_bounds = [constraint for constraint in constraints if constraint.is_upper_bound]
    lower_bounds = [constraint for constraint in constraints if not constraint.is_upper_bound]
    return "\n".join(system), upper_bounds, lower_bounds


def _entering_constraints(d: SimplexDict, entering: str) -> list[_EnteringConstraint]:
    constraints: list[_EnteringConstraint] = []
    for basic_var in d.sorted_basic():
        coeff = d.rows[basic_var].get(entering, Fraction(0))
        if coeff == 0:
            continue
        rhs = d.rhs[basic_var]
        if coeff < 0:
            bound = rhs / (-coeff)
            constraints.append(
                _EnteringConstraint(
                    basic_var=basic_var,
                    rhs=rhs,
                    coeff=coeff,
                    bound=bound,
                    is_upper_bound=True,
                )
            )
        else:
            bound = -rhs / coeff
            constraints.append(
                _EnteringConstraint(
                    basic_var=basic_var,
                    rhs=rhs,
                    coeff=coeff,
                    bound=bound,
                    is_upper_bound=False,
                )
            )
    return constraints


def _zero_entering_constraints(d: SimplexDict, entering: str) -> list[_EnteringConstraint]:
    fallback_rows: list[_EnteringConstraint] = []
    for basic_var in d.sorted_basic():
        fallback_rows.append(
            _EnteringConstraint(
                basic_var=basic_var,
                rhs=d.rhs[basic_var],
                coeff=Fraction(0),
                bound=Fraction(0),
                is_upper_bound=False,
            )
        )
    if fallback_rows:
        return fallback_rows
    return [
        _EnteringConstraint(
            basic_var=entering,
            rhs=Fraction(0),
            coeff=Fraction(0),
            bound=Fraction(0),
            is_upper_bound=False,
        )
    ]


def _constraint_equation_row(constraint: _EnteringConstraint, entering: str) -> str:
    basic_idx = var_index(constraint.basic_var)
    entering_idx = var_index(entering)
    expression = _rhs_plus_entering_latex(constraint.rhs, constraint.coeff, entering_idx)
    return rf"x_{{{basic_idx}}} &= {expression}"


def _constraint_inequality_row(constraint: _EnteringConstraint, entering: str) -> str:
    basic_idx = var_index(constraint.basic_var)
    entering_idx = var_index(entering)
    expression = _rhs_plus_entering_latex(constraint.rhs, constraint.coeff, entering_idx)
    return rf"\underbrace{{ {expression} \ge 0}}_{{x_{{{basic_idx}}} \ge 0}}"


def _constraint_bound_row(constraint: _EnteringConstraint, entering: str) -> str:
    entering_idx = var_index(entering)
    if constraint.coeff == 0:
        return rf"x_{{{entering_idx}}} &\ge 0"
    sign = r"\le" if constraint.is_upper_bound else r"\ge"
    return rf"x_{{{entering_idx}}} &{sign} {_format_bound_latex(constraint.bound)}"


def _rhs_plus_entering_latex(rhs: Fraction, coeff: Fraction, entering_idx: int) -> str:
    if coeff == 0:
        return signed_frac(rhs)
    sign = "+" if coeff > 0 else "-"
    magnitude = abs(coeff)
    coeff_text = "" if magnitude == 1 else frac_to_latex(magnitude)
    spacer = "" if magnitude == 1 else " "
    return f"{signed_frac(rhs)} {sign} {coeff_text}{spacer}\\: x_{{{entering_idx}}}"


def _format_bound_latex(value: Fraction) -> str:
    if value < 0:
        return f"- {frac_to_latex(-value)}"
    return frac_to_latex(value)


def _pivot_equation_latex(d: SimplexDict, entering: str, leaving: str) -> str:
    """Show the pivot row rewritten for the entering variable."""
    e_idx = var_index(entering)
    l_idx = var_index(leaving)
    rhs_L = d.rhs[leaving]
    coeff_LE = d.rows[leaving].get(entering, Fraction(0))

    # Original row: x_L = rhs_L + coeff_LE * x_E + sum_j(...)
    # Rewritten: x_E = -rhs_L/coeff_LE + (1/coeff_LE)*(-x_L) + sum_j(...)
    new_rhs = -rhs_L / coeff_LE
    coeff_leave = Fraction(1) / coeff_LE

    terms_orig = []
    for j in d.sorted_nonbasic():
        c = d.rows[leaving].get(j, Fraction(0))
        if c == 0 or j == entering:
            continue
        s = "+" if c > 0 else "-"
        terms_orig.append(f"{s} {frac_to_latex(abs(c))}\\; x_{{{var_index(j)}}}")

    orig = (f"x_{{{l_idx}}} = {signed_frac(rhs_L)} "
            + (f"{'+ ' if coeff_LE > 0 else '- '}{frac_to_latex(abs(coeff_LE))} x_{{{e_idx}}} " if coeff_LE != 0 else "")
            + " ".join(terms_orig))

    # Rewritten for x_E
    terms_new = []
    for j in d.sorted_nonbasic():
        c = d.rows[leaving].get(j, Fraction(0))
        if c == 0 or j == entering:
            continue
        new_c = -c / coeff_LE
        s = "+" if new_c > 0 else "-"
        terms_new.append(f"{s} {frac_to_latex(abs(new_c))}\\: x_{{{var_index(j)}}}")

    leave_term = f"{'- ' if coeff_leave < 0 else '+ '}{frac_to_latex(abs(coeff_leave))}\\: x_{{{l_idx}}}"
    new_eq = (f"x_{{{e_idx}}} = {signed_frac(new_rhs)} "
              + " ".join(terms_new)
              + f" {leave_term}.")

    return f"$$ {orig} {{\\rm ~~~~then~~~~}} {new_eq}$$"


def _substitution_latex(step: PivotStep) -> str:
    """Show the full substitution for z into the new objective."""
    d = step.dict_before
    entering = step.entering
    d_after = step.dict_after

    c_E = d.obj_coeffs.get(entering, Fraction(0))
    if c_E == 0:
        return ""

    # Pivot expression: x_E = rhs_E_new + sum coeff_j x_j  (from new dict's row for entering)
    pivot_rhs = d_after.rhs[entering]
    pivot_row = d_after.rows[entering]

    def _pivot_expr_str() -> str:
        parts = [signed_frac(pivot_rhs)]
        for j in d_after.sorted_nonbasic():
            c = pivot_row.get(j, Fraction(0))
            if c == 0:
                continue
            s = "+" if c > 0 else "-"
            c_abs = abs(c)
            term = f"x_{{{var_index(j)}}}" if c_abs == 1 else f"{frac_to_latex(c_abs)}\\; x_{{{var_index(j)}}}"
            parts.append(f"{s} {term}")
        return " ".join(parts)

    pivot_expr = _pivot_expr_str()

    # LHS of z = : [obj_val if ≠ 0] + c_E*(pivot_expr) + remaining nonbasic terms
    lhs_parts: List[str] = []

    if d.obj_val != 0:
        lhs_parts.append(signed_frac(d.obj_val))

    # c_E * (pivot_expr)
    if c_E == 1:
        prefix = "+" if lhs_parts else ""
        if lhs_parts:
            lhs_parts.append(f"+ \\left( {pivot_expr} \\right)")
        else:
            lhs_parts.append(f"\\left( {pivot_expr} \\right)")
    elif c_E == -1:
        lhs_parts.append(f"- \\left( {pivot_expr} \\right)")
    else:
        c_str = frac_to_latex(abs(c_E))
        sign = "+" if c_E > 0 else "-"
        if lhs_parts:
            lhs_parts.append(f"{sign} {c_str} \\; \\left( {pivot_expr} \\right)")
        else:
            prefix = "" if c_E > 0 else "-"
            lhs_parts.append(f"{prefix}{c_str} \\; \\left( {pivot_expr} \\right)")

    # Remaining terms in z (all nonbasic j ≠ entering, with nonzero obj_coeff)
    for j in d.sorted_nonbasic():
        if j == entering:
            continue
        c = d.obj_coeffs.get(j, Fraction(0))
        if c == 0:
            continue
        s = "+" if c > 0 else "-"
        c_abs = abs(c)
        term = f"x_{{{var_index(j)}}}" if c_abs == 1 else f"{frac_to_latex(c_abs)}\\; x_{{{var_index(j)}}}"
        lhs_parts.append(f"{s} {term}")

    # RHS: new obj val + new nonbasic terms
    rhs_parts = [signed_frac(d_after.obj_val)]
    for j in d_after.sorted_nonbasic():
        c = d_after.obj_coeffs.get(j, Fraction(0))
        if c == 0:
            continue
        s = "+" if c > 0 else "-"
        c_abs = abs(c)
        term = f"x_{{{var_index(j)}}}" if c_abs == 1 else f"{frac_to_latex(c_abs)}\\; x_{{{var_index(j)}}}"
        rhs_parts.append(f"{s} {term}")

    return f"$$z = {' '.join(lhs_parts)} = {' '.join(rhs_parts)}$$"
