# Bomberino: developer notes

How the static version of Bomberino is built, tested and deployed. For how to
*use* it, see the [README](README.md).

Bomberino generates step-by-step Operations Research exercise sheets (primal
simplex, dual simplex, Gomory cutting planes, branch and bound) and typesets
them to PDF. There is no server: the Python solvers run in
[Pyodide](https://pyodide.org) and the PDF is compiled by pdfTeX built to
WebAssembly ([SwiftLaTeX](https://github.com/SwiftLaTeX/SwiftLaTeX)). Any
static host can serve it, GitHub Pages included.

## Run locally

```bash
python3 tools/serve.py 8000
# open http://127.0.0.1:8000
```

`tools/serve.py` is `python3 -m http.server` on `site/` plus a
`Cache-Control: no-cache` header, so the browser picks up edited files at once.

Opening `index.html` straight from disk does not work, because Web Workers and
`fetch` need http(s).

## How it works

| Path | What it is |
|------|------------|
| `site/index.html`, `app.css`, `app.js` | The arcade UI: problem editor, HUD, PDF preview (PDF.js), fuse-bomb loader. |
| `site/py-worker.js` | Web Worker that loads Pyodide and the files listed in `py/manifest.json`, then answers `solve`, `lucky` and `zip` requests. |
| `site/py/` | The original Python code, cleaned up and without numpy. `api.py` is the only entry point the browser calls. |
| `site/engine/` | SwiftLaTeX pdfTeX worker, patched to work offline (see `tools/texpack/build.cjs`). |
| `site/tex/decla.tex` | The preamble, reduced to what the generated sheets use. |
| `site/tex/texmf.pack.gz` | The LaTeX format and the 164 TeX Live files the sheets need, in one 6.5 MB download. |
| `site/fonts/` | Self-hosted web fonts (Press Start 2P, Chakra Petch). |
| `site/icons/` | Tab icons and the iPhone home-screen icon, made from `mascot.png`. |

On the first visit the browser downloads Pyodide from jsDelivr (Python 3.13)
and the TeX pack (6.5 MB) in parallel. After that, each run takes 0.5–2 s: one
Python call, then one pdfLaTeX pass. A single pass is enough because the
sheets use no cross-references; it gives pixel-identical output to two passes.

External code loaded at runtime:

* Pyodide v0.29.5 from `cdn.jsdelivr.net`
* PDF.js 3.11.174 from `cdnjs.cloudflare.com`

Everything else is in `site/`.

## Deploy to GitHub Pages

1. Push this folder to a GitHub repository.
2. In **Settings → Pages**, set **Source** to **GitHub Actions**.
3. The workflow in `.github/workflows/pages.yml` publishes `site/` on every push to `main`.

With the repository named `bomberino`, the site is served at
`https://<user>.github.io/bomberino/`. All paths in `site/` are relative, so it
works under that subpath unchanged.

The pack is served as a plain `.gz` file. `app.js` gunzips it with
`DecompressionStream` when the server has not already decoded it, so the server
does not need any special configuration.

Some hosts refuse `.py`, `.tex` or `.gz` files; the Claude artifact preview is
one. On such a host, serve the text files with an extra `.txt` suffix and the
pack as a one-entry `.zip`, then point the page at them:

```html
<meta name="bomberino-files" content='{"pack": "<url of the zip>", "textSuffix": ".txt"}'>
```

`tools/artifact_copy.sh OUT_DIR PACK_URL` builds that copy and the zip.

## Maintenance

**Python code.** After adding or renaming a file under `site/py/`, run:

```bash
python3 tools/py_manifest.py
```

**Regression check.** `tests/golden.json.gz` holds 174 cases recorded from the
original Streamlit app (`tools/make_golden.py`). To check them:

```bash
python3 tools/check_golden.py
```

Every case must reproduce the original `.tex` byte for byte. The only
exceptions are the intentional changes that the script lists.

**TeX pack.** Rebuild it whenever `decla.tex` or a writer starts using a new
package, font or TikZ library. It needs Node 18+, a local TeX Live,
`curl` and `unzip`:

```bash
PYTHON=python3 node tools/texpack/build.cjs all
```

This runs five steps:

1. Download and patch the engine.
2. Dump the LaTeX format with the WASM engine itself.
3. Compile every golden case natively, recording each file the engine asks for.
4. Write the pack.
5. Compile everything again using only the pack.

Intermediate files go to `tools/texpack/build/`, which is git-ignored and takes
about 200 MB.

## Changes from the original app

**Bugs fixed**

* Branch and bound and cutting planes no longer crash with
  `list index out of range` or `'NoneType' object has no attribute ...` when
  the LP relaxation is unbounded. They now explain what to change.
* Best-bound node selection treated an LP value of 0 as "no bound".
* Sheet titles are fully escaped for LaTeX (`{ } \ ~ ^ $` were missing).
* Decimal coefficients were silently truncated. The form now requires integers.
* Branch-and-bound trees:
  * In the final tree, nodes overlapped once the tree had more than a few
    levels. It now has a compact layout that never overlaps and is scaled to
    stay on the page.
  * In the per-step trees ("Portion of the branch-and-bound tree"), the
    "Node k" labels were pushed outside the picture with a negative skip. They
    ran into the page header and the text above, and collided with the branch
    labels. The caption could also end up alone at the bottom of a page.
  * In both kinds of tree, "Node k" now sits inside its box and every box is as
    wide as its longest line, so lines such as `⌊z(LP₁)⌋ = 63` no longer wrap.
  * The rest of the B&B sheet is unchanged: `tools/check_golden.py` compares it
    outside the trees.

**Clean-up**

* `decla.tex` went from 9.6 KB to 1.4 KB, and the output is pixel-identical
  on all 185 test pages.
* About 450 lines of unused 2D-plot code were removed (`DRAW_PLOTS` was always
  off).
* numpy was dropped, and the branch-and-bound loop was simplified.
* Two near-identical cutting-plane form writers were merged.

**Known and left as is**

`\documentclass[12pt,A4wide]` gives US Letter pages: `A4wide` is not an
`article` option. Use `a4paper` if A4 is wanted. This would change the output,
so it was not touched here.

## Licenses

| Component | License | Notes |
|-----------|---------|-------|
| SwiftLaTeX engine (`site/engine/`) | AGPL-3.0 | The patched JavaScript is in this repository and `tools/texpack/build.cjs` applies the patches. The `.wasm` is the unmodified upstream build. Keep this source available wherever the site is published. |
| TeX Live files in the pack | Their own free licenses, mostly LPPL | |
| Pyodide | MPL-2.0 | |
| PDF.js | Apache-2.0 | |
| Fonts | SIL Open Font License | |
