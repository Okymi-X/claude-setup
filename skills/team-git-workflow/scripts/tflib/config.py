"""Gate thresholds. Project overrides live in `.teamflow.toml` and are read from the main
branch only, so a task branch can never loosen the gate that judges it."""
import copy
import tomllib

from . import gitutil

DEFAULTS = {
    "srp": {
        "warn_function_lines": 50, "max_function_lines": 80,
        "warn_params": 5, "max_params": 7,
        "warn_complexity": 10, "max_complexity": 15,
        "warn_file_lines": 600,
    },
    "duplication": {"window": 6, "min_chars": 160, "renamed_window": 8, "renamed_min_distinct": 5},
    "index": {"max_file_bytes": 1_000_000},
    "memory": {"max_lines": 300, "max_entry_chars": 500},
}


def _merge(base, over):
    for k, v in over.items():
        if k in base and isinstance(base[k], dict) and isinstance(v, dict):
            _merge(base[k], v)
        elif k in base and isinstance(v, type(base[k])):
            base[k] = v
    return base


def load():
    cfg = copy.deepcopy(DEFAULTS)
    if not gitutil.has_commits():
        return cfg
    text = gitutil.show(f"{gitutil.main_branch()}:.teamflow.toml")
    if text:
        try:
            _merge(cfg, tomllib.loads(text))
        except tomllib.TOMLDecodeError as e:
            gitutil.warn(f".teamflow.toml on main is invalid, using defaults ({e})")
    return cfg
