"""settings.json for the 2.0 window: same file and keys as 1.x, so an update keeps the user's settings."""
import json
import os

import adbcore as core
from common import CHOICES, DEFAULTS, LIMITS
from i18n import t


def path():
    return os.path.join(core.data_dir(), "settings.json")


def used():
    """The program ran here before (1.0.x wrote no settings but always logged). Ask before the first log line."""
    try:
        return os.path.isfile(path()) or os.path.getsize(os.path.join(core.data_dir(), "adb-manager.log")) > 0
    except OSError:
        return False


def load():
    try:
        with open(path(), encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = {}
    if not isinstance(cfg, dict):  # e.g. a file holding [] or "dark"
        cfg = {}
    if isinstance(cfg.get("dark"), bool):  # 1.1.0 setting
        cfg["theme"] = "dark" if cfg.pop("dark") else "light"
    for k, v in DEFAULTS.items():  # a hand-edited value of the wrong type falls back to the default
        if type(cfg.get(k)) is not type(v) or k in CHOICES and cfg[k] not in CHOICES[k]:
            cfg[k] = v
    for k, (lo, hi) in LIMITS.items():
        cfg[k] = min(max(cfg[k], lo), hi)
    return cfg


def save(cfg):
    try:
        with open(path(), "w", encoding="utf-8") as f:
            json.dump(cfg, f)
    except OSError as e:
        core.log(t("save.fail", e=e))
