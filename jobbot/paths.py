"""Where facts live. The real file (profile/facts.json) is git-ignored so private details never reach a public repo."""
import os
from pathlib import Path

def facts_path(root):
    env = os.getenv("JOBBOT_FACTS")
    if env and Path(env).exists():
        return Path(env)
    real = Path(root) / "profile" / "facts.json"
    return real if real.exists() else Path(root) / "profile" / "facts.sample.json"

def facts_write_path(root):
    return Path(root) / "profile" / "facts.json"
