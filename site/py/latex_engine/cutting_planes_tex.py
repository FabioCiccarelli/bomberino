from __future__ import annotations

from fractions import Fraction
from math import floor, gcd, lcm
from typing import Iterable

from latex_engine.common import (
    basis_sets_latex,
    dict_to_latex,
    dual_solution_latex,
    frac_to_latex,
    make_document,
    primal_solution_latex,
    problem_tabular_latex,
    signed_frac,
)
from latex_engine.dual_simplex_tex import (
    _dual_bound_system_latex,
    _dual_dict_from_primal_dict,
    _pivot_equation_latex,
    _substitution_latex,
)
from solvers.cutting_planes import (
    CutSelectionStrategy,
    CuttingPlanesResult,
    GomoryCut,
    gomory_cut_candidates,
)
from utils.fractions_tableau import SimplexDict, var_index
from utils.problem import LPProblem


def write_cutting_planes(
    problem: LPProblem, result: CuttingPlanesResult, title: str = ""
) -> str:
    body = _body(problem, result)
    doc_title = title or f"Cutting Planes Exercise - {problem.name}"
    return make_document(doc_title, body)


def _body(problem: LPProblem, result: CuttingPlanesResult) -> str:
    lp_relaxation = result.lp_relaxation
    lp_opt = lp_relaxation.optimal_dict

    blocks = [
        _problem_statement_box(problem, lp_opt),
        _questions_section(result.cut_selection),
        r"\clearpage",
        _gomory_definition_box(),
        r"\section*{Solution}",
        r"\begin{enumerate}",
        r"\item A possible execution of the cutting-plane algorithm based on Gomory Fractional Cuts for the ILP problem reads as follows.\\",
        r"\begin{itemize}",
    ]

    blocks.append(_initialization_section(problem, lp_opt, []))

    cut_history: list[tuple[SimplexDict, GomoryCut]] = []
    current_opt = lp_opt
    for iteration_index, (cut, dual_result) in enumerate(
        zip(result.cuts, result.dual_results), start=1
    ):
        blocks.append(
            _iteration_section(
                problem=problem,
                iteration_index=iteration_index,
                opt_dict=current_opt,
                selected_cut=cut,
                cut_history=cut_history,
                dual_result=dual_result,
                cut_selection=result.cut_selection,
            )
        )
        if dual_result.status != "optimal" or dual_result.optimal_dict is None:
            break
        cut_history.append((current_opt, cut))
        current_opt = dual_result.optimal_dict

    if result.status == "max_cuts_reached":
        blocks.append(
            r"\begin{tcolorbox}[colback=yellow!10,colframe=yellow!50!black,title=Stopping criterion]"
            r"The maximum number of Gomory Fractional Cuts has been reached before obtaining an integer optimal solution."
            r"\end{tcolorbox}"
        )

    blocks.append(r"\end{itemize}")


    blocks.append(r"\end{enumerate}")
    return "\n".join(blocks)


def _problem_statement_box(problem: LPProblem, lp_opt: SimplexDict) -> str:
    n = problem.n_vars
    m = problem.n_constraints
    return "\n".join(
        [
            r"\begin{center}",
            r"\begin{tcolorbox}[colback=green!7!white,colframe=green!55!black,text width=14cm]",
            (
                f"Consider the following ILP problem in {{canonical maximization form}} with "
                f"$n={n}$ integer variable{'s' if n > 1 else ''} and "
                f"$m={m}$ constraint{'s' if m > 1 else ''}:"
            ),
            r"\bigskip",
            r"\begin{center}",
            problem_tabular_latex(
                problem.c,
                problem.A,
                problem.b,
                problem.n_vars,
                problem.n_constraints,
                integer=True,
            ),
            r"\end{center}",
            r"\bigskip",
            r"\noindent and an optimal simplex dictionary of its LP relaxation in standard form:",
            r"\medskip",
            dict_to_latex(lp_opt),
            r"\end{tcolorbox}",
            r"\end{center}",
        ]
    )


def _questions_section(cut_selection: CutSelectionStrategy) -> str:
    return "\n".join(
        [
            r"\section*{Questions}",
            r"\bigskip",
            r"\begin{enumerate}",
            r"\item Execute the cutting-plane algorithm based on Gomory fractional cuts using:",
            r"\begin{enumerate}",
            r"\item one Gomory fractional cut at each iteration;",
            rf"\item select the cut using the {_cut_selection_rule_name(cut_selection)} rule.",
            r"\end{enumerate}",
            r"Solve the LP problems after adding the Gomory fractional cut using the dual simplex algorithm. Graphically show the optimal solution of the LP problem at each iteration.\\",
            r"\item Graphically show the effect of each Gomory fractional cut on the LP relaxation of the ILP problem in canonical form.",
            r"\end{enumerate}",
        ]
    )


def _gomory_definition_box() -> str:
    return "\n".join(
        [
            r"\medskip",
            r"\begin{center}",
            r"\begin{tcolorbox}[colback=pink!7!white,colframe=pink!55!black,text width=14cm]",
            r"Given a row $i \in \pazocal{B}$ of a simplex dictionary associated with a feasible basic solution such that $\bar b_i$ is fractional, the linear inequality",
            r"\begin{equation*}",
            r"\sum_{j \in \pazocal{N}} \left(\bar a_{ij}-\left\lfloor \bar a_{ij}\right\rfloor\right)\;x_j ~~\ge~~ \bar b_i-\lfloor \bar b_i \rfloor",
            r"\end{equation*}",
            r"is called the {Gomory Fractional Cut} of the generating row $i$.",
            r"A Gomory fractional cut can also be generated by the objective-function row of the simplex dictionary.",
            r"\end{tcolorbox}",
            r"\end{center}",
            r"\medskip",
        ]
    )


def _initialization_section(
    problem: LPProblem,
    opt_dict: SimplexDict,
    cut_history: list[tuple[SimplexDict, GomoryCut]],
) -> str:
    lines = [
        r"\item \red{\textbf{Initialization}}\\",
        rf"In the initialization phase, we relax the integrality constraints of the ILP problem to obtain its LP relaxation, denoted {_lp_name(1)}, and we set the iteration counter $k$ to 1.",
        r"\bigskip",
        rf"Let us consider the {_lp_name(1)} problem in standard form:",
        _form_latex(problem, cut_history, standard=True),
        r"By solving the LP relaxation, we obtain the following optimal dictionary:",
        dict_to_latex(opt_dict),
        rf"where {basis_sets_latex(opt_dict)}.",
        _bar_matrix_block(opt_dict),
        r"\bigskip",
        r"\begin{itemize}",
        r"\item the {basic primal optimal solution} is:",
        primal_solution_latex(opt_dict, r"\tilde"),
        r"\item the basic {dual optimal solution} is:",
        dual_solution_latex(opt_dict, r"\tilde"),
        r"\end{itemize}",
    ]

    lines.append(_lp_status_sentence(problem, 1, opt_dict))
    if not opt_dict.is_integer_solution(problem.n_vars):
        lines.append(_upper_bound_latex(opt_dict, 1))
    lines.extend(_canonical_summary_section(problem, 1, cut_history, opt_dict))
    lines.append(r"\bigskip")
    return "\n".join(lines)


def _iteration_section(
    problem: LPProblem,
    iteration_index: int,
    opt_dict: SimplexDict,
    selected_cut: GomoryCut,
    cut_history: list[tuple[SimplexDict, GomoryCut]],
    dual_result,
    cut_selection: CutSelectionStrategy,
) -> str:
    lines = [
        rf"\item \red{{\textbf{{Iteration {iteration_index}}}}}\\",
        r"\begin{enumerate}",
        r"\item[a)] \textbf{Cut generation phase}\\",
        rf"We have the following simplex dictionary associated with a fractional basic feasible solution of the {_lp_name(iteration_index)} problem in standard form:",
        _dictionary_with_bar_data(opt_dict),
    ]

    candidates = gomory_cut_candidates(opt_dict, selected_cut.cut_var)
    lines.extend(
        _candidate_cut_block(
            problem=problem,
            iteration_index=iteration_index,
            cut_history=cut_history,
            candidates=candidates,
            selected_cut=selected_cut,
            cut_selection=cut_selection,
        )
    )

    lines.extend(
        [
            r"\bigskip",
            r"\item[b)] \textbf{LP re-optimization phase}\\",
        ]
    )
    lines.extend(
        _reoptimization_phase(
            problem=problem,
            iteration_index=iteration_index,
            opt_dict=opt_dict,
            selected_cut=selected_cut,
            cut_history=cut_history,
            dual_result=dual_result,
        )
    )
    lines.append(r"\end{enumerate}")
    lines.append(r"\bigskip")
    return "\n".join(lines)


def _dictionary_with_bar_data(opt_dict: SimplexDict) -> str:
    return "\n".join(
        [
            dict_to_latex(opt_dict),
            rf"where {basis_sets_latex(opt_dict)} and ",
            _bar_matrix_block(opt_dict),
        ]
    )


def _bar_matrix_block(opt_dict: SimplexDict) -> str:
    basic = opt_dict.sorted_basic()
    nonbasic = opt_dict.sorted_nonbasic()
    abar_rows = [
        " & ".join(_signed(-opt_dict.rows[b].get(n, Fraction(0))) for n in nonbasic)
        for b in basic
    ]
    bbar_rows = [_signed(opt_dict.rhs[b]) for b in basic]
    return "\n".join(
        [
            r"\[",
            r"\bar{\boldsymbol A} = \begin{pmatrix}",
            r"\\".join(abar_rows) if abar_rows else r"0",
            r"\end{pmatrix} \qquad",
            r"\bar{\boldsymbol b} = \begin{pmatrix}",
            r"\\".join(bbar_rows) if bbar_rows else r"0",
            r"\end{pmatrix}",
            r"\]",
        ]
    )


def _lp_status_sentence(problem: LPProblem, iteration_index: int, opt_dict: SimplexDict) -> str:
    if opt_dict.is_integer_solution(problem.n_vars):
        return (
            rf"The optimal solution ${{\tilde{{\boldsymbol x}}}}(\,LP_{iteration_index}\,)$ is \textbf{{integer}}. Hence, it is an optimal solution of the ILP problem.\\"
        )
    return (
        rf"The optimal solution ${{\tilde{{\boldsymbol x}}}}(\,LP_{iteration_index}\,)$ is \textbf{{fractional}} and the {_lp_name(iteration_index)} problem is \textbf{{feasible}}.\\"
    )


def _upper_bound_latex(opt_dict: SimplexDict, iteration_index: int) -> str:
    floor_value = floor(opt_dict.obj_val)
    return "\n".join(
        [
            r"We have the upper bound on the optimal value of the ILP problem:",
            r"$$",
            rf"z(~ILP~) ~~\le~~ \underbrace{{\left\lfloor {_signed(opt_dict.obj_val)} \right\rfloor}}_{{={floor_value}}}",
            r"$$",
        ]
    )


def _canonical_summary_section(
    problem: LPProblem,
    iteration_index: int,
    cut_history: list[tuple[SimplexDict, GomoryCut]],
    opt_dict: SimplexDict,
) -> list[str]:
    return [
        rf"For the {_lp_name(iteration_index)} problem in canonical form, we have:",
        _form_latex(problem, cut_history, standard=False),
        rf"An optimal solution of {_lp_name(iteration_index)} is:",
        _original_solution_latex(opt_dict, problem.n_vars, r"\tilde"),
        r"The optimal value is:",
        rf"\[ z(~LP_{iteration_index}~) = {_signed(opt_dict.obj_val)} \]",
    ]


def _form_latex(
    problem: LPProblem, cut_history: list[tuple[SimplexDict, GomoryCut]], standard: bool
) -> str:
    """The problem plus the cuts so far, in canonical (<=) or standard (= with slacks) form."""
    total_vars = problem.n_vars + (problem.n_constraints + len(cut_history) if standard else 0)
    relation = "$=$" if standard else "$\\le$"
    cut_row = _original_space_standard_cut_row if standard else _cut_in_original_space
    ncols = 1 + 2 * total_vars + 2
    lines = [r"\begin{center}", f"\\begin{{tabular}}{{{'r' * ncols}}}"]

    objective_cells = [""] * ncols
    objective_cells[0] = "$\\max$"
    _fill_coefficients(objective_cells, {f"x_{j + 1}": Fraction(problem.c[j]) for j in range(problem.n_vars)}, total_vars)
    lines.append(_tabular_row(objective_cells) + r"\\[2ex]")

    for row_index in range(problem.n_constraints):
        row_cells = [""] * ncols
        coeffs = {f"x_{j + 1}": Fraction(problem.A[row_index][j]) for j in range(problem.n_vars)}
        if standard:
            coeffs[f"x_{problem.n_vars + row_index + 1}"] = Fraction(1)
        _fill_coefficients(row_cells, coeffs, total_vars)
        row_cells[-2] = relation
        row_cells[-1] = f"${_signed(Fraction(problem.b[row_index]))}$"
        lines.append(_tabular_row(row_cells) + r"\\[2ex]")

    expressions = _initial_original_space_expressions(problem)
    for _, cut in cut_history:
        coeffs, rhs = cut_row(problem, cut, expressions)
        row_cells = [""] * ncols
        _fill_coefficients(row_cells, coeffs, total_vars)
        row_cells[-2] = relation
        row_cells[-1] = f"${_signed(rhs)}$"
        lines.append(_tabular_row(row_cells) + r"\\[2ex]")
        _extend_expressions_with_cut(problem, expressions, cut)

    nonnegativity_cells = [""] * ncols
    for position in range(total_vars):
        comma = "," if position < total_vars - 1 else ""
        nonnegativity_cells[2 + 2 * position] = f"$x_{{{position + 1}}}{comma}$"
    nonnegativity_cells[-2] = "$\\ge$"
    nonnegativity_cells[-1] = "$0$"
    lines.append(_tabular_row(nonnegativity_cells) + r"\\")
    lines.extend([r"\end{tabular}", r"\end{center}"])
    return "\n".join(lines)


def _tabular_row(cells: list[str]) -> str:
    return "\t&\t".join(cells)


def _fill_coefficients(cells: list[str], coeffs: dict[str, Fraction], total_vars: int) -> None:
    """Write sign / term cell pairs for x_1..x_total_vars, skipping zero coefficients."""
    first_nonzero = True
    for position in range(total_vars):
        coeff = coeffs.get(f"x_{position + 1}", Fraction(0))
        if coeff == 0:
            continue
        sign_col = 1 + 2 * position
        if first_nonzero:
            cells[sign_col] = "" if coeff > 0 else "$-$"
            first_nonzero = False
        else:
            cells[sign_col] = "$+$" if coeff > 0 else "$-$"
        magnitude = abs(coeff)
        if magnitude == 1:
            cells[sign_col + 1] = f"$x_{{{position + 1}}}$"
        else:
            cells[sign_col + 1] = f"${frac_to_latex(magnitude, display=False)}$\\, $x_{{{position + 1}}}$"



def _original_solution_latex(opt_dict: SimplexDict, n_vars: int, label: str) -> str:
    solution = opt_dict.solution()
    entries = [
        rf"{label}{{x}}_{j} = {_signed(solution.get(f'x_{j}', Fraction(0)))}"
        for j in range(1, n_vars + 1)
    ]
    return "\n".join([r"\[", r",\qquad ".join(entries), r"\]"])


def _candidate_cut_block(
    problem: LPProblem,
    iteration_index: int,
    cut_history: list[tuple[SimplexDict, GomoryCut]],
    candidates: list[GomoryCut],
    selected_cut: GomoryCut,
    cut_selection: CutSelectionStrategy,
) -> list[str]:
    selected_index = next(
        (
            idx
            for idx, candidate in enumerate(candidates, start=1)
            if _same_cut_source(candidate, selected_cut)
        ),
        1,
    )
    expressions = _build_original_space_expressions(problem, cut_history)
    seen_signatures: dict[tuple, GomoryCut] = {}

    lines = [r"\bigskip", r"\begin{itemize}"]
    for candidate in candidates:
        coeffs, rhs = _cut_in_original_space(problem, candidate, expressions)
        signature = _canonical_cut_signature(coeffs, rhs)
        duplicate_of = seen_signatures.get(signature)
        if duplicate_of is None:
            seen_signatures[signature] = candidate
        lines.extend(
            _candidate_cut_item(
                problem=problem,
                iteration_index=iteration_index,
                candidate=candidate,
                expressions=expressions,
                canonical_coeffs=coeffs,
                canonical_rhs=rhs,
                duplicate_of=duplicate_of,
            )
        )
    lines.append(r"\end{itemize}")
    lines.append(_selection_sentence(candidates, selected_index, iteration_index, cut_selection))
    return lines


def _candidate_cut_item(
    problem: LPProblem,
    iteration_index: int,
    candidate: GomoryCut,
    expressions: dict[str, tuple[Fraction, dict[str, Fraction]]],
    canonical_coeffs: dict[str, Fraction],
    canonical_rhs: Fraction,
    duplicate_of: GomoryCut | None,
) -> list[str]:
    underbrace_terms = []
    simplified_terms = []
    for var, original_coeff in sorted(candidate.bar_coeffs.items(), key=lambda item: var_index(item[0])):
        coeff = candidate.fj.get(var, Fraction(0))
        coeff_floor = floor(original_coeff)
        underbrace_terms.append(
            _symbolic_term_latex(
                var,
                coeff,
                rf"\underbrace{{\left({_signed(original_coeff)} - \left\lfloor {_signed(original_coeff)} \right\rfloor\right)}}_{{{_signed(original_coeff)} - {_floor_value_latex(coeff_floor)} = {_signed(coeff)}}}",
                first=not underbrace_terms,
            )
        )
        if coeff != 0:
            simplified_terms.append(_term_latex(var, coeff, first=not simplified_terms))

    rhs_original = candidate.bar_rhs
    rhs_floor_value = floor(rhs_original)
    scaled_coeffs, scaled_rhs, scale = _scaled_cut_data(candidate)
    integer_terms = []
    for var, coeff in sorted(scaled_coeffs.items(), key=lambda item: var_index(item[0])):
        integer_terms.append(_integer_term_latex(var, coeff, first=not integer_terms))

    lines = [rf"\item The Gomory fractional cut generated by the {_cut_source_description(candidate)} is:"]
    lines.extend(
        [
            _display_relation(
                _sum_string(underbrace_terms),
                r"\ge",
                rf"\underbrace{{\left({_signed(rhs_original)} - \left\lfloor {_signed(rhs_original)} \right\rfloor\right)}}_{{{_signed(rhs_original)} - {_floor_value_latex(rhs_floor_value)} = {_signed(candidate.f0)}}}",
            ),
            _display_chain(
                [
                    _relation_latex(_sum_string(simplified_terms), r"\ge", _signed(candidate.f0)),
                    _relation_latex(*_fractional_equation_aligned_latex(candidate.fj, candidate.cut_var, Fraction(-1), candidate.f0)),
                    _relation_latex(*_equation_aligned_latex(scaled_coeffs, candidate.cut_var, -scale, scaled_rhs)),
                ]
            ),
        ]
    )

    if duplicate_of is not None:
        lines.append(
            rf"This Gomory fractional cut is the same as the one generated from the {_cut_source_description(duplicate_of)}."
        )
        return lines

    # lines.extend(
    #     [
    #         r"\bigskip",
    #         r"",
    #         r"By adding the surplus variable with unit coefficient to the fractional cut and then scaling the whole equation, we obtain the Gomory fractional cut in standard form:",
    #         r"$$",
    #         _equation_latex(scaled_coeffs, candidate.cut_var, -scale, scaled_rhs),
    #         r"$$",
    #     ]
    # )

    substituted_vars = [
        var
        for var in sorted(candidate.scaled_fj, key=var_index)
        if var_index(var) > problem.n_vars
    ]
    if substituted_vars:
        lines.append(rf"From the standard form of the {_lp_name(iteration_index)} problem, we have:")
        rows = []
        for var in substituted_vars:
            const, coeffs = expressions[var]
            rows.append((_latex_symbol(var), "=", _expression_latex(problem, const, coeffs)))
        lines.append(_aligned_display(rows))

    substituted_lhs = _substituted_cut_lhs_latex(problem, candidate, expressions)
    lines.extend(
        [
            r"Substituting in the Gomory fractional cut, we can express it in terms of the original variables of the ILP problem:",
            _display_chain(
                [
                    _relation_latex(substituted_lhs, r"\ge", _signed(Fraction(scaled_rhs))),
                    _relation_latex(_linear_combination_latex(problem, canonical_coeffs), r"\le", _signed(canonical_rhs)),
                ]
            ),
        ]
    )
    return lines


def _reoptimization_phase(
    problem: LPProblem,
    iteration_index: int,
    opt_dict: SimplexDict,
    selected_cut: GomoryCut,
    cut_history: list[tuple[SimplexDict, GomoryCut]],
    dual_result,
) -> list[str]:
    next_iteration = iteration_index + 1
    next_history = [*cut_history, (opt_dict, selected_cut)]
    rendered_initial_dict = dual_result.initial_dict
    initial_primal_label = (
        r"basic primal feasible solution"
        if dual_result.initial_dict.is_primal_feasible()
        else r"basic primal non-feasible solution"
    )
    initial_dual_label = (
        r"basic dual feasible solution"
        if dual_result.initial_dict.is_dual_feasible()
        else r"basic dual non-feasible solution"
    )

    lines = [
        rf"Let us consider the {_lp_name(next_iteration)} problem in standard form:",
        _form_latex(problem, next_history, standard=True),
        r"For the added Gomory fractional cut we have:",
        _added_cut_transition_latex(selected_cut),
        r"We then add this equation to the previous optimal dictionary and we obtain the following dictionary:",
        dict_to_latex(rendered_initial_dict),
        rf"where {basis_sets_latex(rendered_initial_dict)}.",
        r"\bigskip",
        r"\begin{itemize}",
        rf"\item the {{{initial_primal_label}}} is:",
        primal_solution_latex(rendered_initial_dict, r"\bar"),
        rf"\item the {{{initial_dual_label}}} is:",
        dual_solution_latex(rendered_initial_dict, r"\bar"),
        r"\end{itemize}",
    ]

    if dual_result.status == "infeasible":
        lines.append(
            r"The current dictionary is dual feasible and primal infeasible, but the dual simplex algorithm certifies that the LP relaxation is infeasible."
        )
        return lines

    if dual_result.steps:
        lines.append(r"")
        for step_index, step in enumerate(dual_result.steps, start=1):
            lines.append(_primal_only_dual_simplex_step_latex(step_index, step))
    else:
        lines.append(rf"The current dictionary is already primal feasible, hence it is optimal for {_lp_name(next_iteration)}.")

    opt_dict = dual_result.optimal_dict
    lines.append(_lp_status_sentence(problem, next_iteration, opt_dict))
    if opt_dict.is_integer_solution(problem.n_vars):
        lines.append(rf"\[ z(~ILP~) = {_signed(opt_dict.obj_val)} \]")
    else:
        lines.append(_upper_bound_latex(opt_dict, next_iteration))
    lines.extend(_canonical_summary_section(problem, next_iteration, next_history, opt_dict))
    return lines


def _cut_source_description(cut: GomoryCut) -> str:
    if cut.source_kind == "objective":
        return "objective-function row"
    return f"{_ordinal_word(cut.row_index or 1)} row"


def _build_original_space_expressions(
    problem: LPProblem, cut_history: list[tuple[SimplexDict, GomoryCut]]
) -> dict[str, tuple[Fraction, dict[str, Fraction]]]:
    expressions = _initial_original_space_expressions(problem)
    for _, cut in cut_history:
        _extend_expressions_with_cut(problem, expressions, cut)
    return expressions


def _initial_original_space_expressions(
    problem: LPProblem,
) -> dict[str, tuple[Fraction, dict[str, Fraction]]]:
    expressions: dict[str, tuple[Fraction, dict[str, Fraction]]] = {}
    original_vars = [f"x_{j + 1}" for j in range(problem.n_vars)]
    for var in original_vars:
        expressions[var] = (
            Fraction(0),
            {name: Fraction(1 if name == var else 0) for name in original_vars},
        )
    for row_index in range(problem.n_constraints):
        expressions[f"x_{problem.n_vars + row_index + 1}"] = (
            Fraction(problem.b[row_index]),
            {
                f"x_{j + 1}": -Fraction(problem.A[row_index][j])
                for j in range(problem.n_vars)
            },
        )
    return expressions


def _extend_expressions_with_cut(
    problem: LPProblem,
    expressions: dict[str, tuple[Fraction, dict[str, Fraction]]],
    cut: GomoryCut,
) -> None:
    const = -cut.f0
    coeffs = {f"x_{j + 1}": Fraction(0) for j in range(problem.n_vars)}
    for var, coefficient in sorted(cut.fj.items(), key=lambda item: var_index(item[0])):
        expr_const, expr_coeffs = expressions[var]
        const += coefficient * expr_const
        for name, value in expr_coeffs.items():
            coeffs[name] += coefficient * value
    expressions[cut.cut_var] = (const, coeffs)


def _cut_in_original_space(
    problem: LPProblem,
    cut: GomoryCut,
    expressions: dict[str, tuple[Fraction, dict[str, Fraction]]],
) -> tuple[dict[str, Fraction], Fraction]:
    const = Fraction(0)
    coeffs = {f"x_{j + 1}": Fraction(0) for j in range(problem.n_vars)}
    for var, coefficient in sorted(cut.scaled_fj.items(), key=lambda item: var_index(item[0])):
        expr_const, expr_coeffs = expressions[var]
        const += Fraction(coefficient) * expr_const
        for name, value in expr_coeffs.items():
            coeffs[name] += Fraction(coefficient) * value
    canonical_coeffs = {
        name: -value
        for name, value in coeffs.items()
        if value != 0
    }
    canonical_rhs = const - Fraction(cut.scaled_rhs)
    return _normalize_inequality(canonical_coeffs, canonical_rhs)


def _normalize_inequality(
    coeffs: dict[str, Fraction], rhs: Fraction
) -> tuple[dict[str, Fraction], Fraction]:
    filtered = {name: Fraction(value) for name, value in coeffs.items() if value != 0}
    values = [rhs, *filtered.values()]
    if not values:
        return {}, Fraction(0)

    scale = 1
    for value in values:
        scale = lcm(scale, value.denominator)

    scaled_coeffs = {
        name: int(scale * value)
        for name, value in filtered.items()
    }
    scaled_rhs = int(scale * rhs)

    common_divisor = 0
    for value in [scaled_rhs, *scaled_coeffs.values()]:
        common_divisor = gcd(common_divisor, abs(value))
    common_divisor = max(common_divisor, 1)

    normalized_coeffs = {
        name: Fraction(value // common_divisor)
        for name, value in scaled_coeffs.items()
        if value // common_divisor != 0
    }
    normalized_rhs = Fraction(scaled_rhs // common_divisor)
    return normalized_coeffs, normalized_rhs


def _expression_latex(
    problem: LPProblem,
    const: Fraction,
    coeffs: dict[str, Fraction],
) -> str:
    parts: list[str] = []
    if const != 0:
        parts.append(_signed(const))
    for var in sorted(coeffs, key=var_index):
        coeff = coeffs[var]
        if coeff == 0:
            continue
        if parts:
            sign = " + " if coeff > 0 else " - "
        else:
            sign = "" if coeff > 0 else "-"
        magnitude = abs(coeff)
        magnitude_latex = "" if magnitude == 1 else f"{frac_to_latex(magnitude, display=False)}\\;"
        parts.append(f"{sign}{magnitude_latex}{_latex_symbol(var)}")
    joined = "".join(parts)
    return joined if joined else "0"


def _linear_combination_latex(problem: LPProblem, coeffs: dict[str, Fraction]) -> str:
    return _expression_latex(problem, Fraction(0), coeffs)


def _substituted_cut_lhs_latex(
    problem: LPProblem,
    candidate: GomoryCut,
    expressions: dict[str, tuple[Fraction, dict[str, Fraction]]],
) -> str:
    parts: list[str] = []
    for var, coefficient in sorted(candidate.scaled_fj.items(), key=lambda item: var_index(item[0])):
        coeff = Fraction(coefficient)
        expr_const, expr_coeffs = expressions[var]
        if var_index(var) <= problem.n_vars:
            content = _latex_symbol(var)
            simple = True
        else:
            content = _expression_latex(problem, expr_const, expr_coeffs)
            simple = False

        prefix = " + " if parts else ""
        magnitude = abs(coeff)
        if magnitude == 1:
            body = content if simple else f"({content})"
        else:
            coeff_latex = frac_to_latex(magnitude, display=False)
            body = f"{coeff_latex}\\;{content}" if simple else f"{coeff_latex}({content})"
        parts.append(prefix + body)
    return "".join(parts) if parts else "0"


def _canonical_cut_signature(
    coeffs: dict[str, Fraction], rhs: Fraction
) -> tuple:
    return tuple(sorted(coeffs.items(), key=lambda item: var_index(item[0]))) + (("rhs", rhs),)


def _selection_sentence(
    candidates: list[GomoryCut],
    selected_index: int,
    iteration_index: int,
    cut_selection: CutSelectionStrategy,
) -> str:
    selected_cut = candidates[selected_index - 1]
    next_iteration = iteration_index + 1
    if cut_selection == "largest_rhs":
        return (
            rf"We select the Gomory fractional cut with the largest right-hand side and we create the {_lp_name(next_iteration)} problem by adding it to the {_lp_name(iteration_index)} problem."
        )
    if cut_selection == "objective_function":
        if selected_cut.source_kind == "objective":
            return (
                rf"We select the Gomory fractional cut generated by the objective-function row and we create the {_lp_name(next_iteration)} problem by adding it to the {_lp_name(iteration_index)} problem."
            )
        return (
            rf"Since the objective-function row does not generate a Gomory fractional cut, we select the first valid Gomory fractional cut and we create the {_lp_name(next_iteration)} problem by adding it to the {_lp_name(iteration_index)} problem."
        )
    return (
        rf"We select the first valid Gomory fractional cut and we create the {_lp_name(next_iteration)} problem by adding it to the {_lp_name(iteration_index)} problem."
    )


def _same_cut_source(left: GomoryCut, right: GomoryCut) -> bool:
    return left.source_kind == right.source_kind and left.source_var == right.source_var


def _added_cut_transition_latex(cut: GomoryCut) -> str:
    scaled_coeffs, scaled_rhs, scale = _scaled_cut_data(cut)
    fractional_row = _fractional_equation_aligned_latex(cut.fj, cut.cut_var, Fraction(-1), cut.f0)
    integer_row = _equation_aligned_latex(scaled_coeffs, cut.cut_var, -scale, scaled_rhs)
    ordered_terms = [
        (var, coeff)
        for var, coeff in sorted(cut.fj.items(), key=lambda item: var_index(item[0]))
    ]
    slack_row = (
        _latex_symbol(cut.cut_var),
        "=",
        _signed(-cut.f0) + _sum_terms(ordered_terms, leading_sign=" + "),
    )
    return _display_chain([
        _relation_latex(*fractional_row),
        _relation_latex(*integer_row),
        _relation_latex(*slack_row),
    ])


def _primal_only_dual_simplex_step_latex(step_index: int, step) -> str:
    primal_before = step.dict_before
    primal_after = step.dict_after
    dual_before = _dual_dict_from_primal_dict(primal_before)

    dual_entering = f"pi_{var_index(step.leaving)}"
    dual_leaving = f"pi_{var_index(step.entering)}"
    optimal_after = primal_after.is_primal_feasible()

    if optimal_after:
        primal_label = r"basic primal optimal solution"
        dual_label = r"basic dual optimal solution"
        solution_label = r"\tilde"
        dictionary_label = r"optimal primal dictionary"
    else:
        primal_label = r"basic primal non-feasible solution"
        dual_label = r"basic dual feasible solution"
        solution_label = r"\bar"
        dictionary_label = r"updated primal dictionary"

    lines = []
    if step_index > 1:
        lines.extend([r"\bigskip", r"\noindent"])
    else:
        lines.append(r"\noindent")

    lines.extend(
        [
            f"If we increase the value of ${_dual_var_latex(dual_entering)}$, we can get a better dual solution. We have:",
            _dual_bound_system_latex(dual_before, dual_entering),
            (
                f"By increasing the value of ${_dual_var_latex(dual_entering)}$ to "
                f"${_bounds_min_latex(step.bounds)}={_signed(step.pi_value)}$, the value of "
                f"${_dual_var_latex(dual_leaving)}$ decreases to $0$. Then we have that:"
            ),
            r"\begin{itemize}",
            rf"\item[] ${_dual_var_latex(dual_entering)}$ becomes a dual basic variable and accordingly ${_latex_symbol(step.leaving)}$ becomes a primal non basic variable",
            rf"\item[] ${_dual_var_latex(dual_leaving)}$ becomes a dual non-basic variable and accordingly ${_latex_symbol(step.entering)}$ becomes a primal basic variable",
            r"\end{itemize}",
            r"\medskip",
            r"We have:",
            _pivot_equation_latex(primal_before, step.entering, step.leaving),
            r"\noindent Substituting into the other equations of the primal dictionary, we get:",
            _substitution_latex(primal_before, step.entering, step.leaving, primal_after),
            rf"Accordingly, we now have the following {dictionary_label}:",
            r"\medskip",
            dict_to_latex(primal_after),
            r"\bigskip",
            rf"where {basis_sets_latex(primal_after)} and",
            r"\bigskip",
            r"\begin{itemize}",
            rf"\item the {{{primal_label}}} is:",
            primal_solution_latex(primal_after, solution_label),
            rf"\item the {{{dual_label}}} is:",
            dual_solution_latex(primal_after, solution_label),
            r"\end{itemize}",
        ]
    )
    return "\n".join(lines)


def _bounds_min_latex(bounds: list[tuple[str, Fraction, Fraction]]) -> str:
    values = ", ".join(_signed(bound) for _, _, bound in bounds)
    return rf"\min \left\{{{values}\right\}}"


def _dual_var_latex(name: str) -> str:
    prefix, index = name.split("_", 1)
    if prefix == "pi":
        return rf"\pi_{{{index}}}"
    return _latex_symbol(name)


def _bar_data_block(opt_dict: SimplexDict, iteration_index: int) -> str:
    basic = opt_dict.sorted_basic()
    nonbasic = opt_dict.sorted_nonbasic()
    abar_rows = [
        " & ".join(_signed(-opt_dict.rows[b].get(n, Fraction(0))) for n in nonbasic)
        for b in basic
    ]
    bbar_rows = [_signed(opt_dict.rhs[b]) for b in basic]
    floor_value = floor(opt_dict.obj_val)
    return "\n".join(
        [
            r"Accordingly, we have:",
            r"$$",
            r"\bar{\boldsymbol A} = \begin{bmatrix}",
            r"\\".join(abar_rows) if abar_rows else r"0",
            r"\end{bmatrix} \qquad",
            r"\bar{\boldsymbol b} = \begin{bmatrix}",
            r"\\".join(bbar_rows) if bbar_rows else r"0",
            r"\end{bmatrix}",
            r"$$",
            r"and the optimal solution value is:",
            r"$$",
            rf"z(\mathrm{{LP}}_{iteration_index}) = {_signed(opt_dict.obj_val)},",
            r"\qquad",
            rf"\left\lfloor z(\mathrm{{LP}}_{iteration_index}) \right\rfloor = \underbrace{{\left\lfloor {_signed(opt_dict.obj_val)} \right\rfloor}}_{{ = {floor_value}}}",
            r"$$",
            rf"so we have $z(\mathrm{{ILP}}) \le {floor_value}$.\\",
        ]
    )


def _original_space_standard_cut_row(
    problem: LPProblem,
    cut: GomoryCut,
    expressions: dict[str, tuple[Fraction, dict[str, Fraction]]],
) -> tuple[dict[str, Fraction], Fraction]:
    coeffs, rhs = _cut_in_original_space(problem, cut, expressions)
    row_coeffs = dict(coeffs)
    row_coeffs[cut.cut_var] = Fraction(1)
    return row_coeffs, rhs


def _scaled_cut_data(cut: GomoryCut) -> tuple[dict[str, int], int, int]:
    return dict(cut.scaled_fj), cut.scaled_rhs, cut.display_scale


def _equation_latex(
    coeffs: dict[str, int], cut_var: str, cut_var_coeff: int, rhs: int
) -> str:
    ordered_terms = sorted(coeffs.items(), key=lambda item: var_index(item[0]))
    pieces: list[str] = []
    for idx, (var, coeff) in enumerate(ordered_terms):
        pieces.append(_integer_term_latex(var, coeff, first=idx == 0))
    pieces.append(_integer_term_latex(cut_var, cut_var_coeff, first=not pieces))
    return _sum_string(pieces) + rf" = {rhs}"


def _fractional_equation_latex(
    coeffs: dict[str, Fraction], cut_var: str, cut_var_coeff: Fraction, rhs: Fraction
) -> str:
    ordered_terms = sorted(coeffs.items(), key=lambda item: var_index(item[0]))
    pieces: list[str] = []
    for idx, (var, coeff) in enumerate(ordered_terms):
        pieces.append(_term_latex(var, coeff, first=idx == 0))
    pieces.append(_term_latex(cut_var, cut_var_coeff, first=not pieces))
    return _sum_string(pieces) + rf" = {_signed(rhs)}"


def _integer_term_latex(var: str, coeff: int, first: bool) -> str:
    if coeff == 0:
        return ""
    sign = ""
    magnitude = abs(coeff)
    if coeff < 0:
        sign = "-"
    elif not first:
        sign = "+"
    if magnitude == 1:
        return rf"{sign} {_latex_symbol(var)}".strip()
    return rf"{sign} {magnitude}\;{_latex_symbol(var)}".strip()


def _sum_terms(
    entries: Iterable[tuple[str, Fraction]], leading_sign: str = ""
) -> str:
    parts = []
    for var, coeff in entries:
        if coeff == 0:
            continue
        if not parts:
            if leading_sign:
                sign = leading_sign if coeff > 0 else leading_sign.replace("+", "-")
            else:
                sign = "" if coeff > 0 else "-"
        else:
            sign = " + " if coeff > 0 else " - "
        magnitude = frac_to_latex(abs(coeff))
        if abs(coeff) == 1:
            parts.append(rf"{sign}{_latex_symbol(var)}")
        else:
            parts.append(rf"{sign}{magnitude}\;{_latex_symbol(var)}")
    return "".join(parts)


def _sum_string(parts: list[str]) -> str:
    filtered = [part for part in parts if part]
    return " ".join(filtered) if filtered else "0"


def _term_latex(var: str, coeff: Fraction, first: bool) -> str:
    sign = "" if first else "+"
    if coeff < 0:
        sign = "-"
    magnitude = frac_to_latex(abs(coeff))
    if abs(coeff) == 1:
        return rf"{sign} {_latex_symbol(var)}".strip()
    return rf"{sign} {magnitude}\;{_latex_symbol(var)}".strip()


def _symbolic_term_latex(var: str, coeff: Fraction, coeff_latex: str, first: bool) -> str:
    sign = "" if first else "+"
    if coeff < 0:
        sign = "-"
    return rf"{sign} {coeff_latex}\;{_latex_symbol(var)}".strip()


def _dominates(left: dict[str, Fraction], right: dict[str, Fraction]) -> bool:
    keys = set(left) | set(right)
    return all(left.get(key, Fraction(0)) <= right.get(key, Fraction(0)) for key in keys) and any(
        left.get(key, Fraction(0)) < right.get(key, Fraction(0)) for key in keys
    )


def _same_coefficients(left: dict[str, Fraction], right: dict[str, Fraction]) -> bool:
    keys = set(left) | set(right)
    return all(left.get(key, Fraction(0)) == right.get(key, Fraction(0)) for key in keys)


def _ordinal_word(index: int) -> str:
    return {1: "first", 2: "second", 3: "third", 4: "fourth"}.get(index, f"{index}th")


def _signed(value: Fraction | int) -> str:
    return signed_frac(Fraction(value), display=False)


def _floor_value_latex(value: int) -> str:
    return f"({value})" if value < 0 else str(value)


def _cut_selection_rule_name(cut_selection: CutSelectionStrategy) -> str:
    if cut_selection == "first_valid":
        return "first valid cut"
    if cut_selection == "objective_function":
        return "objective-function cut"
    return "largest right-hand side"


def _lp_name(index: int) -> str:
    return rf"$LP_{index}$"


def _equation_aligned_latex(
    coeffs: dict[str, int], cut_var: str, cut_var_coeff: int, rhs: int
) -> tuple[str, str, str]:
    equation = _equation_latex(coeffs, cut_var, cut_var_coeff, rhs)
    left, right = equation.split(" = ", 1)
    return left, "=", right


def _fractional_equation_aligned_latex(
    coeffs: dict[str, Fraction], cut_var: str, cut_var_coeff: Fraction, rhs: Fraction
) -> tuple[str, str, str]:
    equation = _fractional_equation_latex(coeffs, cut_var, cut_var_coeff, rhs)
    left, right = equation.split(" = ", 1)
    return left, "=", right


def _relation_latex(left: str, relation: str, right: str) -> str:
    return f"{left} {relation} {right}"


def _display_relation(left: str, relation: str, right: str) -> str:
    return "\n".join([r"\[", _relation_latex(left, relation, right), r"\]"])


def _display_chain(expressions: list[str]) -> str:
    separator = r" \quad \Rightarrow \quad "
    return "\n".join([r"\[", separator.join(expressions), r"\]"])


def _latex_symbol(name: str) -> str:
    if "_" not in name:
        return name
    prefix, index = name.split("_", 1)
    return rf"{prefix}_{{{index}}}"


def _aligned_display(rows: list[tuple[str, str, str]]) -> str:
    body = []
    for left, relation, right in rows:
        body.append(f"{left} &{relation} {right}")
    return "\n".join([
        r"\[",
        r"\begin{aligned}",
        r" \\".join(body),
        r"\end{aligned}",
        r"\]",
    ])

