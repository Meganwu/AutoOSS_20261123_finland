"""Helpers shared by every runner (scan, move, ...)."""
import io
import json
import base64
import asyncio


def fig_to_data_url(fig):
    """Convert a Matplotlib figure into a string the browser can show as an image."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    buf.seek(0)
    return "data:image/png;base64," + base64.b64encode(buf.read()).decode("utf-8")


def _points(points):
    """[[x, y], ...] as plain floats (accepts lists of numpy values, arrays or None)."""
    if points is None:
        return []
    return [[float(p[0]), float(p[1])] for p in points]


def detection_result(scan_action, panel, meta="", molecules=None, obstacles=None):
    """A "result" message for a detection figure that the page can pick from.

    The current matplotlib figure is saved with the axes filling the whole
    image (no ticks, no padding), so a fraction of the image width/height maps
    directly to the scan extent in nm. Returns None if there is no figure or
    no scan frame (scan_action.img_prop) to map it to.
    """
    from matplotlib import pyplot as plt
    fig = plt.gcf()
    img_prop = getattr(scan_action, "img_prop", None)
    if not fig.get_axes() or img_prop is None:
        return None

    x0, x1, y0, y1 = (float(v) for v in img_prop.scan_bound)
    ax = fig.gca()
    for other in list(fig.axes):      # drop colorbars etc.
        if other is not ax:
            other.remove()
    fig.set_size_inches(6, 6 * (y1 - y0) / (x1 - x0))
    ax.set_position([0, 0, 1, 1])
    ax.set_axis_off()
    ax.set_aspect("auto")
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)   # no bbox_inches="tight": keep the exact frame
    plt.close("all")
    return {
        "type": "result",
        "panel": panel,
        "meta": meta,
        "image": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8"),
        "extent": [x0, x1, y0, y1],        # nm: left, right, bottom, top
        "molecules": _points(molecules),   # nm: [[x, y], ...] selected molecule candidates
        "obstacles": _points(obstacles),   # nm: [[x, y], ...] other detected objects
    }


def store_detection(runner, mol_candidates, mol_obs, mol_candidates_obs):
    """Keep a detection on the runner: the detector's own split (for going back
    to it) and the split in use (replaced by apply_mol_selection)."""
    runner.detected_mol_candidates = list(mol_candidates)
    runner.detected_mol_obs = list(mol_obs)
    runner.mol_candidates = mol_candidates
    runner.mol_obs = mol_obs
    runner.mol_candidates_obs = mol_candidates_obs


def apply_mol_selection(runner, params, send_to_ui):
    """Apply the page's option: params["use"] = "detected" or "selection".

    "detected": mol_candidates / mol_obs exactly as detected.
    "selection": the selected molecules become runner.mol_candidates and the
    selected obstacles runner.mol_obs, exactly; nothing selected gives an
    empty list.
    "edited": params["mol_candidates"] / params["mol_obs"] typed on the page.
    Also updates runner.mol_candidates_obs.
    """
    if params.get("use") == "edited":
        apply_edited_lists(runner, params, send_to_ui)
        return
    if getattr(runner, "detected_mol_candidates", None) is None:
        raise ValueError("Nothing detected yet. Scan and click Detect first.")
    mols, obs = runner.detected_mol_candidates, runner.detected_mol_obs
    if params.get("detected_counts") != [len(mols), len(obs)]:
        raise ValueError("The selection belongs to an older detection. Click Detect again.")

    custom = params.get("use", "selection") == "selection"   # "detected": the detector's split
    if custom:   # exactly what is selected; an empty group gives an empty list
        mol_idx = set(params.get("selected_molecule_idx") or [])
        obs_idx = set(params.get("selected_obstacle_idx") or [])
        runner.mol_candidates = [m for i, m in enumerate(mols) if i in mol_idx]
        runner.mol_obs = [o for i, o in enumerate(obs) if i in obs_idx]
    else:
        runner.mol_candidates, runner.mol_obs = list(mols), list(obs)
    runner.mol_candidates_obs = runner.mol_candidates + runner.mol_obs
    _report_lists(runner, "custom" if custom else "detected", send_to_ui)


def _parse_points(value, name):
    """[[x, y], ...] from the page -> list of [float, float]; ValueError if malformed."""
    if value is None:
        raise ValueError(f"{name} is missing or not a valid list.")
    if not isinstance(value, list):
        raise ValueError(f"{name} must be a list like [[1, 2], [3, 4]].")
    out = []
    for i, p in enumerate(value, 1):
        if (not isinstance(p, (list, tuple)) or len(p) != 2
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in p)):
            raise ValueError(f"{name}: item {i} must be [x, y] with two numbers.")
        out.append([float(p[0]), float(p[1])])
    return out


def apply_edited_lists(runner, params, send_to_ui):
    """Use the mol_candidates / mol_obs lists typed on the page (nm), as they are."""
    runner.mol_candidates = _parse_points(params.get("mol_candidates"), "mol_candidates")
    runner.mol_obs = _parse_points(params.get("mol_obs"), "mol_obs")
    runner.mol_candidates_obs = runner.mol_candidates + runner.mol_obs
    _report_lists(runner, "edited", send_to_ui)


def _report_lists(runner, source, send_to_ui):
    """Log the lists now in use and tell the page (a "selection" message)."""
    def fmt(pts):
        return ", ".join(f"({float(p[0]):.2f}, {float(p[1]):.2f})" for p in pts) or "none"
    what = {"custom": "selection", "detected": "detection", "edited": "edited lists"}[source]
    send_to_ui({"type": "log", "data": f"Using the {what}: {len(runner.mol_candidates)} molecule "
                                       f"candidate(s), {len(runner.mol_obs)} obstacle(s)."})
    send_to_ui({"type": "log", "data": f"mol_candidates: {fmt(runner.mol_candidates)}"})
    send_to_ui({"type": "log", "data": f"mol_obs: {fmt(runner.mol_obs)}"})
    send_to_ui({"type": "selection", "source": source,
                "n_mol": len(runner.mol_candidates), "n_obs": len(runner.mol_obs),
                "mol_candidates": _points(runner.mol_candidates), "mol_obs": _points(runner.mol_obs)})


def make_sender(websocket, loop):
    """Return a function that sends a message to the page from a worker thread."""
    def send_to_ui(msg_dict):
        asyncio.run_coroutine_threadsafe(
            websocket.send_text(json.dumps(msg_dict)), loop)
    return send_to_ui


class BaseRunner:
    """Common state for every routine. Subclasses implement run_process()."""

    name = "routine"   # shown in messages, e.g. "scan", "move"

    def __init__(self):
        self.is_running = False
        self.owner = None   # the WebSocket connection that started the run

    def run_process(self, params, websocket, loop):
        raise NotImplementedError
