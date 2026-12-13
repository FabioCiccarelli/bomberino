"""Write one .tex per golden payload (plus tricky titles) for the TeX pack build.

    python tools/texpack/samples.py <outdir>
"""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "site" / "py"))
import api  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
cases = json.load(gzip.open(ROOT / "tests" / "golden.json.gz", "rt", encoding="utf-8"))
payloads = [c["payload"] for c in cases]
extra_titles = ["Esercizio — dualità e però “ottimo”", "Résumé: naïve façade ‘quoted’ – ok", "A_b {c} 50% & $x$ #1 ~^\\"]
for i, title in enumerate(extra_titles):
    payloads.append({"algo": "primal_simplex", "title": title, "nVars": 2, "nConstraints": 2,
                     "c": [3, 2], "A": [[1, 1], [2, 1]], "b": [4, 6]})
n = 0
for i, p in enumerate(payloads):
    res = json.loads(api.solve(json.dumps(p)))
    if "tex" in res:
        (out / f"case{i:03d}.tex").write_text(res["tex"], encoding="utf-8")
        n += 1
print(f"{n} documents in {out}")
