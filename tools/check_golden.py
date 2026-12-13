"""Check the Pyodide Python code against golden outputs of the original app.

    python tools/check_golden.py [tests/golden.json.gz]

Every case must reproduce the original .tex byte for byte, except the
documented intentional changes listed in INTENTIONAL below.
"""
from __future__ import annotations

import difflib
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "site" / "py"))
import api  # noqa: E402

GOLDEN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "golden.json.gz"

# B&B trees (the per-step ones with their caption, and the final summary tree).
TREES = re.compile(
    r"(?:\\noindent\\begin\{minipage\}\{\\linewidth\}\n)?Portion of the branch-and-bound tree:.*?\\end\{center\}"
    r"(?:\n\\end\{minipage\})?|\\def\\textSummary.*?\\end\{center\}", re.S)
RESULT_KEYS = ("status", "optimalValue", "iterations", "solution")


def same_but_tree(expected: dict, got: dict) -> bool:
    return ("tex" in expected and "tex" in got and all(got.get(k) == expected[k] for k in RESULT_KEYS)
            and TREES.sub("", expected["tex"]) == TREES.sub("", got["tex"]))


# Original behaviour we changed on purpose: (predicate on payload, expected, got; reason)
INTENTIONAL = [
    (lambda p, e, g: p["title"].startswith("Sheet #1"), "title escaping now covers { } \\ ~ ^ $"),
    (lambda p, e, g: p["algo"] in ("cutting_planes", "branch_and_bound") and p["A"] == [[-1, 1]],
     "unbounded relaxation: clear error instead of a crash"),
    (lambda p, e, g: p["algo"] == "branch_and_bound" and same_but_tree(e, g),
     "B&B trees: no overlaps, one-line boxes, Node k inside (rest of the sheet identical)"),
]

cases = json.load(gzip.open(GOLDEN, "rt", encoding="utf-8"))
same = failed = 0
changed: Counter = Counter()
for case in cases:
    payload, expected = case["payload"], case["expected"]
    got = json.loads(api.solve(json.dumps(payload)))
    if "error" in expected:
        ok = "error" in got and (got["error"] == expected["error"])
    else:
        ok = all(got.get(k) == expected[k] for k in ("status", "optimalValue", "iterations", "solution", "tex"))
    if ok:
        same += 1
        continue
    reason = next((r for pred, r in INTENTIONAL if pred(payload, expected, got)), None)
    if reason:
        changed[reason] += 1
        continue
    failed += 1
    print(f"FAIL {payload['algo']} {payload['title']!r}")
    if "tex" in got and "tex" in expected:
        diff = difflib.unified_diff(expected["tex"].splitlines(), got["tex"].splitlines(), lineterm="", n=1)
        print("\n".join(list(diff)[:30]))
    else:
        print("   expected:", expected.get("error") or expected.get("status"), "| got:", got.get("error") or got.get("status"))
for reason, n in changed.items():
    print(f"intentionally changed ({n}): {reason}")
print(f"\n{len(cases)} cases: {same} identical, {sum(changed.values())} intentionally changed, {failed} failed")
sys.exit(1 if failed else 0)
