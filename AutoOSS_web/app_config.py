"""Settings for one AutoOSS installation, stored in config.json in the project folder
(the folder above AutoOSS_web/).

The file is created with the defaults below on first start. It is edited from
the Dashboard's Connect panel (the last used Nanonis address is saved there),
or by hand while the server is stopped.
"""
import copy
import json
import threading
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent   # project folder (AutoOSS_web/..)
CONFIG_PATH = APP_DIR / "config.json"

DEFAULTS = {
    # Where the web page is served. "127.0.0.1" = this PC only.
    # Use "0.0.0.0" to let other PCs on the network open the page (anyone who
    # can reach it can then control the instrument).
    "server": {"host": "127.0.0.1", "port": 8000, "open_browser": True},

    # Nanonis TCP interface (Nanonis: File > Settings > TCP Programming Interface).
    # version = the RT Engine number from Nanonis > Help > Info.
    "nanonis": {
        "ip": "127.0.0.1",
        "port": 6501,
        "version": 15094,
        "connect_timeout_s": 5,
        "auto_connect": False,   # connect when the server starts
    },

    # Two different folders:
    # data_directory: where the user saves AutoOSS results, kept separate from
    #   the Nanonis files ("Results folder" on the Dashboard). Routines copy or
    #   write their outputs here (e.g. the move searches' .dat copies).
    "data_directory": str(Path.home() / "AutoOSS_data"),

    # main_nanonis_directory: where Nanonis itself writes its files (its session
    #   folder). AutoOSS only reads from it, e.g. the .dat files of a move search
    #   (main_nanonis_directory=... in MoveModule). Runners get it from
    #   main_nanonis_directory() below; "Nanonis folder" on the Dashboard.
    #   No default: it differs on every PC and session. Set it on the Dashboard.
    "main_nanonis_directory": "",
}
# Each PC keeps its own config.json (not in git): put machine-specific values
# there or on the Dashboard, never in the code.

_lock = threading.Lock()


def _merge(defaults, values):
    """Defaults overlaid with values, so keys added in new versions appear."""
    out = copy.deepcopy(defaults)
    for key, value in (values or {}).items():
        if isinstance(out.get(key), dict) and isinstance(value, dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load():
    """Read config.json (creating it with the defaults if it is missing)."""
    with _lock:
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg = _merge(DEFAULTS, json.load(f))
        else:
            cfg = copy.deepcopy(DEFAULTS)
            _write(cfg)
        return cfg


def update(changes):
    """Merge changes into config.json and return the new settings."""
    cfg = _merge(load(), changes)
    with _lock:
        _write(cfg)
    return cfg


def _write(cfg):
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    tmp.replace(CONFIG_PATH)


def data_directory():
    """The user's results folder (config.json: data_directory), created if needed."""
    path = Path(load()["data_directory"])
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


def main_nanonis_directory():
    """The folder Nanonis writes to (config.json: main_nanonis_directory), for every
    runner in AutoOSS_web/. Call it when the folder is needed: it is read fresh each time,
    so a change on the Dashboard (Nanonis folder) applies without a restart."""
    path = load()["main_nanonis_directory"].strip()
    if not path:
        raise ValueError("The Nanonis folder is not set. Set it on the Dashboard "
                         "(Nanonis connection > Nanonis folder) and click Save folders.")
    return path
