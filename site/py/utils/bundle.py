"""Build the downloadable ZIP with the LaTeX sources."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

# site/tex holds decla.tex and logo.png (the same layout is mirrored in Pyodide's FS).
TEX_ASSETS = Path(__file__).resolve().parents[2] / "tex"


def build_zip(tex: str) -> bytes:
    """ZIP with main.tex + decla.tex + logo.png: compiles standalone with pdflatex."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.tex", tex)
        for name in ("decla.tex", "logo.png"):
            path = TEX_ASSETS / name
            if path.exists():
                zf.write(path, name)
    return buf.getvalue()
