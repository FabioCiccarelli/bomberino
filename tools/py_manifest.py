"""Write site/py/manifest.json: the Python files the Pyodide worker loads.

    python tools/py_manifest.py
"""
import json
from pathlib import Path

PY = Path(__file__).resolve().parents[1] / "site" / "py"
files = sorted(str(p.relative_to(PY)) for p in PY.rglob("*.py") if "__pycache__" not in p.parts)
(PY / "manifest.json").write_text(json.dumps(files, indent=1) + "\n")
print(f"{len(files)} files -> {PY / 'manifest.json'}")
