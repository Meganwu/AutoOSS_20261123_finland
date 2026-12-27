import os
# Must be set before numpy/torch-related libraries load
os.environ["KMP_DUPLICATE_LIB_OK"] = "True"

import json
import asyncio
import threading
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # draw figures without opening windows

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import app_config
from .instrument import Instrument

from .scanrunner import ScanRunner
from .moverunner import MoveRunner
from .dissrunner import DissRunner
from .assemrunner import AssemRunner
from .scanonerunner import ScanOneRunner


START_PAGE = "/main.html"   # page opened at http://localhost:8000/
STATIC_DIR = Path(__file__).resolve().parent / "static"

# Tasks that work without an instrument (e.g. loading a goal file).
OFFLINE_TASKS = {"upload_goal", "apply_selection"}


# ============================================================
# App and instrument
# ============================================================
# The server starts without a Nanonis connection. The user connects from the
# Dashboard (IP, port, version); the instrument then gives the controller and
# modules to every runner.

autooss_main = FastAPI(title="AutoOSS")


@autooss_main.middleware("http")
async def no_stale_pages(request, call_next):
    """Browsers must re-check pages, scripts and styles on every load (a quick
    304 if unchanged), so an updated page never runs with an old cached script."""
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-cache"
    return response

scan_runner = ScanRunner(None, None)
move_runner = MoveRunner(None, None, None)
diss_runner = DissRunner(None, None, None)
assem_runner = AssemRunner(None, None, None)
scanone_runner = ScanOneRunner(None, None, None, None)

ALL_RUNNERS = [scan_runner, move_runner, diss_runner, assem_runner, scanone_runner]

instrument = Instrument(ALL_RUNNERS)


@autooss_main.on_event("startup")
async def auto_connect():
    nanonis = app_config.load()["nanonis"]
    if not nanonis.get("auto_connect"):
        print("Not connected to a Nanonis yet: connect from the Dashboard.")
        return
    try:
        await asyncio.to_thread(instrument.connect, nanonis["ip"], nanonis["port"],
                                nanonis["version"], nanonis.get("connect_timeout_s", 5))
        print(f"Connected to Nanonis at {nanonis['ip']}:{nanonis['port']}.")
    except Exception as e:
        print(f"Auto-connect to {nanonis['ip']}:{nanonis['port']} failed: {e}")


# ============================================================
# One WebSocket handler, reused for every runner
# ============================================================

async def serve_runner(websocket: WebSocket, runner):
    await websocket.accept()
    loop = asyncio.get_running_loop()

    try:
        while True:
            message = json.loads(await websocket.receive_text())
            action = message.get("action")
            print(f"[{runner.name}] received: {action}")

            if action == "start":
                task = (message.get("params") or {}).get("task")
                if not instrument.connected and task not in OFFLINE_TASKS:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "data": "Not connected to a Nanonis. Connect on the Dashboard first.",
                    }))
                    continue

                # One instrument: only one routine may run at a time
                # busy = next((r for r in ALL_RUNNERS if r.is_running), None)
                # if busy:
                #     await websocket.send_text(json.dumps({
                #         "type": "error",
                #         "data": f"The {busy.name} routine is running. Stop it or wait for it to finish.",
                #     }))
                #     continue

                runner.is_running = True
                runner.owner = websocket
                threading.Thread(
                    target=runner.run_process,
                    args=(message["params"], websocket, loop),
                    daemon=True,
                ).start()

            elif action == "stop":
                runner.is_running = False

    except WebSocketDisconnect:
        # Stop only if the page that started this routine was closed
        if runner.owner is websocket:
            runner.is_running = False


@autooss_main.websocket("/ws/scan")
async def websocket_scan(websocket: WebSocket):
    await serve_runner(websocket, scan_runner)


@autooss_main.websocket("/ws/move")
async def websocket_move(websocket: WebSocket):
    await serve_runner(websocket, move_runner)


@autooss_main.websocket("/ws/diss")
async def websocket_diss(websocket: WebSocket):
    await serve_runner(websocket, diss_runner)


@autooss_main.websocket("/ws/assem")
async def websocket_assemble(websocket: WebSocket):
    await serve_runner(websocket, assem_runner)


@autooss_main.websocket("/ws/scanone")
async def websocket_scanone(websocket: WebSocket):
    await serve_runner(websocket, scanone_runner)


# ============================================================
# Connection and settings
# ============================================================

class ConnectRequest(BaseModel):
    ip: str
    port: int = 6501
    version: int = 15094
    data_directory: str | None = None
    main_nanonis_directory: str | None = None


class FoldersRequest(BaseModel):
    data_directory: str | None = None           # Results folder (the user's own)
    main_nanonis_directory: str | None = None   # Nanonis folder (where Nanonis writes)


def _folder_changes(req):
    """The non-empty folder fields of a request, as config.json changes."""
    changes = {}
    for key in ("data_directory", "main_nanonis_directory"):
        value = getattr(req, key, None)
        if value is not None and value.strip():
            changes[key] = value.strip()
    return changes


def _connection_payload():
    cfg = app_config.load()
    return {**instrument.status(), "settings": {
        **cfg["nanonis"],
        "data_directory": cfg["data_directory"],
        "main_nanonis_directory": cfg["main_nanonis_directory"],
    }}


@autooss_main.get("/api/connection")
async def get_connection():
    return _connection_payload()


@autooss_main.post("/api/connect")
async def connect(req: ConnectRequest):
    ip = req.ip.strip()
    if not ip:
        raise HTTPException(400, "Enter the IP address of the Nanonis PC.")
    if any(r.is_running for r in ALL_RUNNERS):
        raise HTTPException(409, "A routine is running. Stop it before changing the connection.")

    changes = {"nanonis": {"ip": ip, "port": req.port, "version": req.version}, **_folder_changes(req)}
    cfg = app_config.update(changes)   # remember the last used settings

    try:
        await asyncio.to_thread(instrument.connect, ip, req.port, req.version,
                                cfg["nanonis"].get("connect_timeout_s", 5))
    except Exception as e:
        raise HTTPException(502, f"Could not connect to {ip}:{req.port}: {e}")
    return _connection_payload()


@autooss_main.post("/api/folders")
async def save_folders(req: FoldersRequest):
    """Save the Results and Nanonis folders; allowed while connected. Runners read
    them when they need them, so the next use picks up the change."""
    changes = _folder_changes(req)
    if not changes:
        raise HTTPException(400, "Enter a folder.")
    app_config.update(changes)
    # Saved even if not found (e.g. a network drive that is offline now); the page warns.
    missing = await asyncio.to_thread(lambda: [p for p in changes.values() if not Path(p).is_dir()])
    return {**_connection_payload(), "missing": missing}


BROWSE_MAX = 2000   # folders listed at most


def _drives():
    """Drive roots (C:\\, Y:\\, ...) on Windows; "/" elsewhere."""
    if os.name != "nt":
        return ["/"]
    return [f"{d}:\\" for d in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(f"{d}:\\")]


def _browse(path):
    """Subfolders of `path` for the Dashboard's folder picker. Empty path: the drives.
    Lists folder names and a file count only, never file contents."""
    if not path:
        return {"path": "", "parent": None, "dirs": [], "files": 0, "drives": _drives()}
    p = Path(path).expanduser()
    if not p.is_dir():
        raise HTTPException(404, f"Folder not found: {path}")
    p = p.resolve()
    dirs, files = [], 0
    try:
        with os.scandir(p) as it:
            for entry in it:
                try:
                    if entry.is_dir():
                        if not entry.name.startswith(("$", ".")):
                            dirs.append(entry.name)
                    else:
                        files += 1
                except OSError:
                    continue
    except PermissionError:
        raise HTTPException(403, f"No permission to open {p}")
    dirs.sort(key=str.lower)
    parent = str(p.parent) if p.parent != p else ""   # "" = back to the drive list
    return {"path": str(p), "parent": parent, "dirs": dirs[:BROWSE_MAX],
            "more": max(0, len(dirs) - BROWSE_MAX), "files": files, "drives": _drives()}


@autooss_main.get("/api/browse")
async def browse(path: str = ""):
    # In a thread: a slow or offline network drive must not block the server.
    return await asyncio.to_thread(_browse, path.strip())


@autooss_main.post("/api/disconnect")
async def disconnect():
    try:
        await asyncio.to_thread(instrument.disconnect)
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    return _connection_payload()


# ============================================================
# Plain HTTP routes
# ============================================================

@autooss_main.get("/api/health")
async def health():
    return {"ok": True, "connected": instrument.connected,
            "running": {r.name: r.is_running for r in ALL_RUNNERS}}


@autooss_main.get("/api/scan_presets")
async def get_scan_presets():
    """The scan_params_<name> presets of test_param.py, for the pages' Scan settings."""
    from .runner_common import scan_presets, DEFAULT_SCAN_PRESET
    keys = ("Scan_bias", "Scan_current", "Scan_speed", "Scan_pixels", "Scan_proportional_gain", "Scan_time_constant")
    presets = {name: {k: p[k] for k in keys if k in p} for name, p in scan_presets().items()}
    return {"default": DEFAULT_SCAN_PRESET, "presets": presets}


@autooss_main.get("/api/approach_params")
async def get_approach_params():
    """approach_params of default_action_params.py, the defaults of the Scan page's Approach box."""
    from AutoOSS.action_modules.default_action_params import approach_params
    return {name: approach_params[name] for name in ("update_approach", "auto_approach")}


@autooss_main.get("/")
async def get_index():
    return RedirectResponse(START_PAGE)


# Must stay LAST: serves static/*.html and static/images/...
autooss_main.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
