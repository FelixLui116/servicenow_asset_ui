"""Read optional machine-specific values excluded from version control."""
import json
import sys
from functools import lru_cache
from pathlib import Path

@lru_cache(maxsize=1)
def _local_values():
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    path = base / "servicenow_private_config.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))

def private_value(key, default):
    return _local_values().get(key, default)
