<p align="center">
  <img src="site/mascot.png" width="130" alt="Bomberino, a cartoon bomb with glasses">
</p>

<h1 align="center">Bomberino</h1>

<p align="center">
  <b>Your OR buddy.</b> Step-by-step solutions to Operations Research exercises, as a PDF, right in your browser.<br><br>
  <a href="https://fabiociccarelli.github.io/bomberino/"><b>▶&nbsp;&nbsp;Open Bomberino</b></a>
</p>

![Bomberino solving a branch-and-bound exercise](docs/img/hero.png)

You give Bomberino a small linear or integer linear program. It solves the
program with one of the methods from the course and writes out every step: each
dictionary, pivot, cut and node. You get a PDF of the full solution and its
LaTeX source.

You don't need to install anything or create an account.

## How to use it

### 1. Pick a method

Choose one of the four buttons under **Select stage**:

| Method | What the sheet shows |
|---|---|
| **Primal simplex** | The simplex method, starting from the slack basis. |
| **Dual simplex** | The dual simplex method, starting from a dual feasible dictionary. |
| **Cutting planes** | The LP relaxation, then Gomory cuts until the solution is integer. |
| **Branch & bound** | Each node of the tree solved with the dual simplex method, then the whole tree. |

Each method keeps its own problem, so switching between methods loses nothing.

### 2. Write the problem

Set the number of **variables** (2 or 3) and **constraints** (1 to 3) with the
**−** and **+** buttons, then fill in the coefficients. The problem always has
this form, with integer variables for cutting planes and branch & bound:

> max *c x*  subject to  *A x* ≤ *b*, *x* ≥ 0

Bomberino highlights any cell that breaks these rules:

* Coefficients must be whole numbers between −999 and 999.
* **Primal simplex, cutting planes, branch & bound:** right-hand sides must be ≥ 0.
* **Dual simplex:** objective coefficients must be ≤ 0, so the starting
  dictionary is dual feasible. Right-hand sides may be negative.

To skip typing, use these buttons:

* **Random** writes a small random problem for the chosen method.
* **Example** brings back the example.
* **Undo** reverts the last Random, Example or size change.

### 3. Set the options and solve

<img src="docs/img/options.png" width="380" align="right" alt="Branch-and-bound options, sheet title and the Solve button">

Two methods have options:

* **Cutting planes**, under **Cut rule**: choose the row that generates the
  Gomory cut.
  * **First valid**: the first fractional row.
  * **Objective row**: the objective row.
  * **Largest RHS**: the row whose right-hand side has the largest
    fractional part.
* **Branch & bound**:
  * **Branch on**: the variable to branch on, either the one with the smallest
    index or the most fractional one.
  * **Explore**: the next node to solve, in FIFO, LIFO or best-bound order.
  * **First child**: the child to explore first, the ≤ branch (down) or the
    ≥ branch (up).

**Sheet title** is the title printed on the PDF.

Then press **Solve**, or Ctrl + Enter.

<br clear="right">

<p align="center">
  <img src="docs/img/solving.png" width="420" alt="The bomb's fuse burns while Bomberino works">
</p>

While Bomberino works, the bomb's fuse burns. The first visit is slower,
because the browser has to download Python and LaTeX. After that, each run
takes a couple of seconds.

### 4. Read the result

<img src="docs/img/result.png" width="440" align="right" alt="Result: optimal value, solution and the branch-and-bound tree">

The top of the screen shows the optimal value *z\**, the status (Optimal,
Infeasible, Unbounded, …), the number of pivots, cuts or nodes, the number of
pages, and the optimal solution *x\**.

Below it are three tabs:

* **PDF** shows the full worked solution. For branch & bound, the last page
  shows the whole tree.
* **LaTeX** shows the source, with a **Copy** button.
* **Log** shows the pdfLaTeX log, if something goes wrong.

The buttons next to the tabs:

* **PDF ↓** downloads the PDF.
* **ZIP ↓** downloads the LaTeX source with everything it needs to compile, so
  you can open it in Overleaf, for instance.
* **Open ↗** opens the PDF in a new tab.

If you only need the LaTeX, turn off **Build PDF** before solving: it is faster.

<br clear="right">

## Good to know

* **It's private.** Everything runs in your browser, so your problems are never
  sent anywhere. The page remembers your last problems for your next visit.
* **It's exact.** All the arithmetic uses fractions, so the numbers on the sheet
  match the ones you would get by hand.
* **It works on phones and tablets** as well as on computers.
* **Use it to check your work.** Solve the exercise on paper first, then compare.

## Credits

Created by [Fabio Ciccarelli](https://fabiociccarelli.github.io).
For the course material, look [here](https://fabiofurini.github.io/teaching/).

Bomberino runs on [Pyodide](https://pyodide.org) (Python in the browser),
[SwiftLaTeX](https://github.com/SwiftLaTeX/SwiftLaTeX) (pdfTeX compiled to
WebAssembly) and [PDF.js](https://mozilla.github.io/pdf.js/). Licenses, how it
works and how to maintain it: [DEVELOPMENT.md](DEVELOPMENT.md).
