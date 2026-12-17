#!/bin/sh
# Optional exact-parsing backend for teamflow. Safe to re-run.
# Creates <skill>/.venv with a pinned tree-sitter-language-pack, downloads the grammars once
# (the only network access teamflow ever needs), then verifies they load cache-only.
set -eu
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
VENV="$SKILL/.venv"
PIN="tree-sitter-language-pack==1.29.0"

[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet --disable-pip-version-check "$PIN"
"$VENV/bin/python" - "$SKILL/scripts" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
import tree_sitter_language_pack as tslp
from tflib import treesitter
tslp.prefetch(treesitter.SUPPORTED)
missing = [l for l in treesitter.SUPPORTED if l != "python" and treesitter._load(l) is None]
if missing:
    sys.exit(f"grammars not loadable cache-only: {missing}")
print(f"tree-sitter backend ready: {len(treesitter.SUPPORTED)} languages, cache {tslp.cache_dir()}")
EOF
