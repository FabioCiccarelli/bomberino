"""Shared LaTeX helpers used by all writers."""
from __future__ import annotations
from fractions import Fraction
from typing import Dict, List, Optional

from utils.fractions_tableau import SimplexDict, var_index


# ------------------------------------------------------------------ #
# Fraction → LaTeX
# ------------------------------------------------------------------ #

def frac_to_latex(f: Fraction, display: bool = True) -> str:
    """Convert Fraction to LaTeX. Integers stay as integers."""
    if f.denominator == 1:
        return str(f.numerator)
    cmd = r"\dfrac" if display else r"\frac"
    return f"{cmd}{{{abs(f.numerator)}}}{{{f.denominator}}}"


def signed_frac(f: Fraction, display: bool = True) -> str:
    """Return '-\\dfrac{a}{b}' or '\\dfrac{a}{b}' with sign prefix."""
    if f < 0:
        return f"-{frac_to_latex(-f, display)}"
    return frac_to_latex(f, display)


def coeff_var_latex(coeff: Fraction, var: str, first: bool = False) -> str:
    """
    Format a term like '- \\dfrac{3}{2}\\, x_1'.
    If first=True, no leading sign for positive coefficients.
    Returns (sign_str, value_str) as a 2-column LaTeX table pair.
    Actually returns a pair of strings: (sign_cell, term_cell).
    """
    abs_c = abs(coeff)
    sign = "+" if coeff > 0 else "-"

    if abs_c == 1:
        term = f"${var}$"
    elif abs_c.denominator == 1:
        term = f"${abs_c.numerator}$\\, ${var}$"
    else:
        term = f"$\\dfrac{{{abs_c.numerator}}}{{{abs_c.denominator}}}$\\, ${var}$"

    return f"${'+ ' if sign == '+' else '-'}$", term


# ------------------------------------------------------------------ #
# SimplexDict → LaTeX tabular
# ------------------------------------------------------------------ #

def dict_to_latex(d: SimplexDict, highlight_leaving: Optional[str] = None) -> str:
    """
    Render a SimplexDict as LaTeX equation*/cases/tabular block.
    Rows: basic vars sorted by index, then z (objective).
    Columns: var = rhs  ±  coeff var  ±  coeff var ...
    """
    lines = []
    lines.append(r"\begin{equation*}")
    lines.append(r"\begin{cases}")
    lines.append(r"\begin{tabular}{rrrrrrrrrrrrrrrrrrr}")

    nonbasic_sorted = d.sorted_nonbasic()

    def render_row(lhs: str, rhs_val: Fraction, coeffs: Dict[str, Fraction], last_row: bool = False) -> str:
        parts: List[str] = []
        # LHS
        parts.append(f"${_latex_symbol(lhs)}$ &$=$ &${signed_frac(rhs_val)}$")
        # Coefficients in sorted nonbasic order
        for j in nonbasic_sorted:
            c = coeffs.get(j, Fraction(0))
            if c == 0:
                parts.append("& &")
                continue
            sign = "+" if c > 0 else "-"
            abs_c = abs(c)
            if abs_c == 1:
                term = f"${_latex_symbol(j)}$"
            elif abs_c.denominator == 1:
                term = f"${abs_c.numerator}$\\, ${_latex_symbol(j)}$"
            else:
                term = f"$\\dfrac{{{abs_c.numerator}}}{{{abs_c.denominator}}}$\\, ${_latex_symbol(j)}$"
            parts.append(f"&\t${sign}$\t&\t{term}")
        row = "\t".join(parts)
        if not last_row:
            row += r"\\[2ex]"
        return row

    for b in d.sorted_basic():
        lines.append(render_row(b, d.rhs[b], d.rows[b]))

    # Objective row
    lines.append(render_row("z", d.obj_val, d.obj_coeffs, last_row=True))

    lines.append(r"\end{tabular}")
    lines.append(r"\end{cases}")
    lines.append(r"\end{equation*}")
    return "\n".join(lines)


def _latex_symbol(name: str) -> str:
    if "_" not in name:
        return name
    prefix, index = name.split("_", 1)
    if prefix == "pi":
        return rf"\pi_{{{index}}}"
    return rf"{prefix}_{{{index}}}"


# ------------------------------------------------------------------ #
# Basis set notation
# ------------------------------------------------------------------ #

def basis_sets_latex(d: SimplexDict) -> str:
    """Return '\\pazocal{B}=\\{1,2\\}$ and $\\pazocal{N}=\\{3,4\\}'."""
    B = sorted(var_index(v) for v in d.basic_vars)
    N = sorted(var_index(v) for v in d.nonbasic_vars)
    b_str = ",".join(str(i) for i in B)
    n_str = ",".join(str(i) for i in N)
    return f"$\\pazocal{{B}}=\\{{{b_str}\\}}$ and $\\pazocal{{N}}=\\{{{n_str}\\}}$"


# ------------------------------------------------------------------ #
# Solution display
# ------------------------------------------------------------------ #

def primal_solution_latex(d: SimplexDict, label: str = r"\bar") -> str:
    """Render primal basic/nonbasic solution line."""
    sol = d.solution()
    all_vars = sorted(sol.keys(), key=var_index)
    basic_set = set(d.basic_vars)
    basic_parts = [
        f"{label} x_{{{var_index(v)}}}={signed_frac(sol[v])}"
        for v in all_vars if v in basic_set
    ]
    nonbasic_parts = [
        f"{label} x_{{{var_index(v)}}}={signed_frac(sol[v])}"
        for v in all_vars if v not in basic_set
    ]
    parts = ",~~".join(basic_parts) + r",~~~~~~" + ",~~".join(nonbasic_parts)
    return f"$${parts}~~\\mathrm{{~~of~value~~~}} {frac_to_latex(d.obj_val)}$$"


def dual_solution_latex(d: SimplexDict, label: str = r"\bar") -> str:
    """
    Dual solution: pi_j = -obj_coeff[j] for nonbasic j (dual variables for nonbasic),
                   pi_i = 0 for basic i (dual variables for basic).
    Display: basic pi's first (=0), then nonbasic.
    """
    basic_parts = [
        f"{label} \\pi_{{{var_index(v)}}}=0"
        for v in d.sorted_basic()
    ]
    nonbasic_parts = [
        f"{label} \\pi_{{{var_index(v)}}}={signed_frac(-d.obj_coeffs.get(v, Fraction(0)))}"
        for v in d.sorted_nonbasic()
    ]
    parts = ",~~".join(basic_parts) + r",~~~~~~" + ",~~".join(nonbasic_parts)
    return f"$${parts}~~\\mathrm{{~~of~value~~~}} {frac_to_latex(d.obj_val)}$$"


# ------------------------------------------------------------------ #
# Problem statement helpers
# ------------------------------------------------------------------ #

def problem_tabular_latex(c, A, b, n_vars: int, n_constraints: int, integer: bool = False) -> str:
    """Canonical form problem in a tabular environment."""
    lines = []
    lines.append(r"\begin{tabular}{rrrrrrrrrrrrr}")

    # Objective row
    obj_terms = []
    for j in range(n_vars):
        cj = int(c[j])
        if cj == 0:
            continue
        if cj == 1:
            obj_terms.append(f"$x_{{{j+1}}}$")
        elif cj == -1:
            obj_terms.append(f"$-x_{{{j+1}}}$")
        else:
            obj_terms.append(f"${cj}$\\, $x_{{{j+1}}}$")

    obj_str = "\t&\t$+$\t&\t".join(obj_terms)
    lines.append(f"$\\max$\t&\t\t{obj_str}\t\t\t\\\\[2ex]")

    # Constraint rows
    for i in range(n_constraints):
        terms = []
        for j in range(n_vars):
            aij = int(A[i][j])
            if aij == 0:
                continue
            if aij == 1:
                terms.append(f"$x_{{{j+1}}}$")
            else:
                terms.append(f"${aij}$\\, $x_{{{j+1}}}$")
        row_str = "\t&\t$+$\t&\t".join(terms)
        bi = int(b[i])
        lines.append(f"\t&\t{row_str}\t&\t$\\le$\t&\t${bi}$\t\\\\[2ex]")

    # Non-negativity
    # Last var has no trailing comma
    var_cells = []
    for j in range(n_vars):
        trail = "," if j < n_vars - 1 else ""
        var_cells.append(f"$x_{{{j+1}}}{trail}$")
    vars_str = "\t&\t\t&\t".join(var_cells)
    if integer:
        lines.append(f"\t&\t{vars_str}\t&\t$\\in$\t&\t$\\Z_{{\\ge 0}}$\t\\\\")
    else:
        lines.append(f"\t&\t{vars_str}\t&\t$\\ge$\t&\t$0$\t\\\\")

    lines.append(r"\end{tabular}")
    return "\n".join(lines)


def standard_form_tabular_latex(c, A, b, n_vars: int, n_constraints: int,
                                  extra_constraints: Optional[List] = None) -> str:
    """Standard form (equality) tabular, optionally with extra rows."""
    lines = [r"\begin{tabular}{rrrrrrrrrrrrr}"]

    # Objective
    obj_terms = []
    for j in range(n_vars):
        cj = int(c[j])
        if cj == 0:
            continue
        obj_terms.append(f"${'+' if cj > 0 else ''}{cj}$\\, $x_{{{j+1}}}$" if abs(cj) != 1
                         else f"${'−' if cj < 0 else ''}x_{{{j+1}}}$")
    obj_str = "\t&\t$+$\t&\t".join(
        (f"${cj}$\\, $x_{{{j+1}}}$" if abs(int(c[j])) > 1 else f"\\,\t$x_{{{j+1}}}$")
        for j in range(n_vars) if int(c[j]) != 0
    )
    lines.append(f"$\\max$\t&\t\t{obj_str}\t\\\\[2ex]")

    # Original constraints (with slack)
    for i in range(n_constraints):
        terms = []
        for j in range(n_vars):
            aij = int(A[i][j])
            if aij == 0:
                continue
            if abs(aij) == 1:
                terms.append(f"{'−' if aij < 0 else ''}$x_{{{j+1}}}$")
            else:
                terms.append(f"${aij}$\\, $x_{{{j+1}}}$")
        row_str = "\t&\t".join(terms)
        slack = f"x_{{{n_vars + i + 1}}}"
        lines.append(f"\t&\t{row_str}\t&\t$+$\t&\t${slack}$\t\t\t&\t$=$\t&\t${int(b[i])}$\t\\\\[2ex]")

    # Non-negativity
    all_vars = [f"$x_{{{j+1}}},$" for j in range(n_vars + n_constraints + (len(extra_constraints) if extra_constraints else 0))]
    vars_str = "\t&\t\t&\t".join(all_vars)
    lines.append(f"\t&\t{vars_str}\t&\t$\\ge$\t&\t$0$\t\\\\")
    lines.append(r"\end{tabular}")
    return "\n".join(lines)


# ------------------------------------------------------------------ #
# Document wrapper
# ------------------------------------------------------------------ #

_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
    "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
}


def _escape_latex(s: str) -> str:
    """Escape every LaTeX special character in user-provided text."""
    return "".join(_LATEX_ESCAPES.get(ch, ch) for ch in s)


def make_document(title: str, body: str) -> str:
    """Wrap body in full LaTeX document using decla.tex preamble."""
    safe_title = _escape_latex(title)
    return (
        r"\documentclass[12pt,A4wide]{article}" + "\n"
        r"\input{decla}" + "\n\n"
        r"\begin{document}" + "\n"
        r"\pagestyle{fancy}" + "\n"
        r"\setcounter{page}{1}" + "\n\n"
        r"{\bf Last update: \today}" + "\n\n"
        r"\bigskip\bigskip" + "\n\n"
        r"\begin{center}" + "\n"
        r"{\huge \bf " + "\n" + safe_title + "\n}\n"
        r"\vspace*{1cm}" + "\n"
        r"\end{center}" + "\n\n"
        r"\bigskip\bigskip" + "\n\n"
        + body + "\n\n"
        r"\end{document}" + "\n"
    )
