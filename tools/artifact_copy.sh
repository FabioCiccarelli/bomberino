#!/bin/bash
# Build a copy of site/ for hosts that refuse .py, .tex and .gz files (such as
# the Claude artifact preview):
#   - .py and .tex files get a .txt suffix,
#   - the TeX pack becomes a one-entry zip ($OUT-pack.zip) to upload separately,
#   - index.html gets <meta name="bomberino-files"> pointing at PACK_URL.
#
#   tools/artifact_copy.sh OUT_DIR PACK_URL
set -euo pipefail
SRC="$(cd "$(dirname "$0")/../site" && pwd)"
OUT="$1"
PACK_URL="$2"
rm -rf "$OUT"
cp -r "$SRC" "$OUT"
find "$OUT" -name __pycache__ -prune -exec rm -rf {} +
find "$OUT/py" -name '*.py' -exec mv {} {}.txt \;
mv "$OUT/tex/decla.tex" "$OUT/tex/decla.tex.txt"
rm "$OUT/tex/texmf.pack.gz"
python3 - "$SRC/tex/texmf.pack.gz" "$OUT-pack.zip" "$OUT/index.html" "$PACK_URL" <<'PY'
import json, sys, zipfile, pathlib
pack, zip_out, index, url = sys.argv[1:]
with zipfile.ZipFile(zip_out, "w", compression=zipfile.ZIP_STORED) as z:
    z.write(pack, "texmf.pack.gz")
p = pathlib.Path(index)
s = p.read_text()
meta = "<meta name=\"bomberino-files\" content='%s'>\n" % json.dumps({"pack": url, "textSuffix": ".txt"})
anchor = '<link rel="icon"'
assert s.count(anchor) == 1
p.write_text(s.replace(anchor, meta + anchor))
PY
echo "site copy: $OUT"
echo "pack zip:  $OUT-pack.zip"
