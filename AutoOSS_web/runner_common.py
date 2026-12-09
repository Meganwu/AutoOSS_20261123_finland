"""Helpers shared by every runner (scan, move, ...)."""
import io
import json
import base64
import asyncio


# ============================================================
# Scan settings: keep what Nanonis has, or use a preset
# ============================================================
# The pages send params["scan_settings"]:
#   "current": keep the bias, setpoint, speed, pixels and frame set in Nanonis now
#   "preset" : use params["scan_preset"] (e.g. "large" -> scan_params_large in
#              test_param.py) on the current frame. This was the only behaviour before.
SCAN_PRESET_PREFIX = "scan_params_"
DEFAULT_SCAN_PRESET = "large"


def scan_presets():
    """Every scan_params_<name> dict in test_param.py, as {name: dict}."""
    import test_param
    return {name[len(SCAN_PRESET_PREFIX):]: value for name, value in vars(test_param).items()
            if name.startswith(SCAN_PRESET_PREFIX) and isinstance(value, dict)}


def read_nanonis_scan_settings(nano_control, scan_action):
    """Copy the frame, bias, setpoint, speed and pixels set in Nanonis into
    scan_action, so perform_single_scan writes the same values back (no change)."""
    x, y, w, h, angle = nano_control.Scan.FrameGet()
    scan_action.Scan_center_x, scan_action.Scan_center_y = x * 1e9, y * 1e9
    scan_action.Scan_size_w, scan_action.Scan_size_h = w * 1e9, h * 1e9
    scan_action.Scan_angle = angle
    scan_action.Scan_bias = float(nano_control.Bias.Get())                     # V
    scan_action.Scan_current = float(nano_control.ZController.SetpntGet()) * 1e9   # A -> nA
    scan_action.Scan_speed = float(nano_control.Scan.SpeedGet()[0]) * 1e9      # m/s -> nm/s
    scan_action.Scan_pixels = int(nano_control.Scan.BufferGet()[2])


def scan_settings_text(scan_action):
    sa = scan_action
    return (f"bias {sa.Scan_bias:g} V, setpoint {sa.Scan_current:g} nA, "
            f"speed {sa.Scan_speed:g} nm/s, {sa.Scan_pixels} px")


def prepare_scan(nano_control, scan_action, params, send_to_ui=None, scan_center=None, scan_size=None):
    """Set scan_action up for the next perform_single_scan, as chosen on the page
    (see above). The frame is the one in Nanonis unless scan_center / scan_size are
    given (the repeated scan moves the frame)."""
    # Imported here so this module also loads without the instrument packages.
    from AutoOSS.action_modules.scan_utils import scan_region_params_update

    mode = params.get("scan_settings", "preset")
    if mode == "current":
        read_nanonis_scan_settings(nano_control, scan_action)
        scan_region_params_update(nano_control, scan_action, None,
                                  scan_center=scan_center, scan_size=scan_size)
        label = "Nanonis settings"
    elif mode == "preset":
        name = params.get("scan_preset") or DEFAULT_SCAN_PRESET
        presets = scan_presets()
        if name not in presets:
            raise ValueError(f"Unknown scan preset '{name}'. Available: {', '.join(sorted(presets))}.")
        scan_region_params_update(nano_control, scan_action, scan_params_default=presets[name], keep=True,
                                  scan_center=scan_center, scan_size=scan_size)
        label = f"preset '{name}'"
    else:
        raise ValueError(f"Unknown scan_settings '{mode}' (use 'current' or 'preset').")

    if send_to_ui is not None:
        send_to_ui({"type": "log", "data": f"Scan settings: {label} ({scan_settings_text(scan_action)})."})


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


def _framed_png(fig, extent, limits=None):
    """PNG of the figure's main axes filling the whole image (no ticks, no padding),
    so a fraction of the image width/height maps directly to `extent` in nm.
    limits: (xmin, xmax, ymin, ymax) of the axes; None keeps the axes' own limits."""
    from matplotlib import pyplot as plt
    x0, x1, y0, y1 = extent
    ax = fig.gca()
    for other in list(fig.axes):      # drop colorbars etc.
        if other is not ax:
            other.remove()
    fig.set_size_inches(6, 6 * (y1 - y0) / (x1 - x0))
    ax.set_position([0, 0, 1, 1])
    ax.set_axis_off()
    ax.set_aspect("auto")
    if limits is not None:
        ax.set_xlim(limits[0], limits[1])
        ax.set_ylim(limits[2], limits[3])

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)   # no bbox_inches="tight": keep the exact frame
    plt.close("all")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")


def scan_frame_extent(scan_action):
    """[left, right, bottom, top] in nm of the frame last set on scan_action, or None."""
    try:
        cx, cy = float(scan_action.Scan_center_x), float(scan_action.Scan_center_y)
        w, h = float(scan_action.Scan_size_w), float(scan_action.Scan_size_h)
    except (AttributeError, TypeError, ValueError):
        return None
    if not (w > 0 and h > 0):
        return None
    return [cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2]


def scan_result(scan_action, panel, meta=""):
    """A "result" message for a raw scan image (drawn by get_scan_img in pixels),
    with msg.extent = the scan frame in nm, so the page can show the nm
    coordinates under the cursor. Returns None if there is no figure or frame."""
    from matplotlib import pyplot as plt
    fig = plt.gcf()
    extent = scan_frame_extent(scan_action)
    if not fig.get_axes() or extent is None:
        return None
    image = _framed_png(fig, extent)   # imshow's own limits: exactly the pixel grid
    return {"type": "result", "panel": panel, "meta": meta, "image": image, "extent": extent}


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

    extent = [float(v) for v in img_prop.scan_bound]
    return {
        "type": "result",
        "panel": panel,
        "meta": meta,
        "image": _framed_png(fig, extent, limits=extent),
        "extent": extent,                  # nm: left, right, bottom, top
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
