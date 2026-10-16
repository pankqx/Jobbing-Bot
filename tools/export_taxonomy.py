"""Writes docs/taxonomy.json from jobbot/taxonomy.py so the website and the Python code share ONE concept list."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jobbot import taxonomy as tx
out = {"cats": tx.CATEGORIES, "T": {k: [v[0], v[1], v[2], v[3]] for k, v in tx.T.items()}}
(ROOT / "docs" / "taxonomy.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
print("wrote docs/taxonomy.json with", len(tx.T), "concepts")
