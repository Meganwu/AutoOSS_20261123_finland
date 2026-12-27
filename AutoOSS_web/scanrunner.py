import math

from matplotlib import pyplot as plt

from AutoOSS.action_modules.update_region import *   # GridScan, ...
from AutoOSS.action_modules.action_utils import *      # scan_region_params_update, ...
from AutoOSS.action_modules.approach_module import Update_approach, Auto_approach, plot_terrace_labels
from test_param import *

from .app_config import main_nanonis_directory   # main_nanonis_directory(): the folder Nanonis writes to
from .runner_common import BaseRunner, prepare_scan, scan_result


class ScanRunner(BaseRunner):
    """Scan page. Tasks (params["task"]):

        update_approach     retract, move to a new area with the coarse motor (approach_module)
        auto_approach       Nanonis auto approach                             (approach_module)
        scan                one scan of the current frame       -> "scan" card
        grid_scan           repeated scan over the bounds       -> "scan" card
        detect_global_prop  global properties of the last image -> "global_prop" card + metrics box
        detect_mol          molecules on the last image         -> "detection" card   (BaseRunner.do_detect)
        detect              same as detect_mol (voice, older pages)
        apply_selection     use the molecules picked on the page                      (BaseRunner)
    """

    name = "scan"
    TASKS = {
        "update_approach": "do_update_approach",
        "auto_approach": "do_auto_approach",
        "scan": "do_scan",
        "grid_scan": "do_grid_scan",
        "detect_global_prop": "do_detect_global_prop",
        "detect_mol": "do_detect",
        "detect": "do_detect",
        "apply_selection": "do_apply_selection",
    }

    def __init__(self, nano_control, scan_action):
        super().__init__()
        self.nano_control = nano_control
        self.scan_action = scan_action

        # Grid of regions for the repeated scan. Kept between runs, so the next
        # "Start scan" continues where the last one stopped.
        self.grid = None
        self._grid_key = None


    def do_update_approach(self, params, send_to_ui):
        """Coarse motor: retract, move to a new area, move back towards the surface."""
        p = params["update_approach"]      # keys of approach_params["update_approach"]
        for name in ("retract_moves", "approach_moves"):
            moves = ", ".join(f"{d} {steps} x {repeat}" for d, steps, repeat in p[name])
            send_to_ui({"type": "log", "data": f"{name}: {moves or 'none'}"})
        send_to_ui({"type": "log", "data": "Withdrawing the tip, then moving the coarse motor..."})
        Update_approach(self.nano_control, p, should_stop=lambda: not self.is_running)
        if self.is_running:
            send_to_ui({"type": "log", "data": "Coarse move finished. The tip is withdrawn: run Auto approach next."})

    def do_auto_approach(self, params, send_to_ui):
        """Nanonis auto approach, then the scanning setpoint and gain."""
        p = params["auto_approach"]        # keys of approach_params["auto_approach"]
        send_to_ui({"type": "log", "data": f"Auto approach at {p['setpoint_approach']:g} nA..."})
        Auto_approach(self.nano_control, p, should_stop=lambda: not self.is_running)
        # Still on after max_approach_time: switch it off, the page can no longer stop it.
        if self.is_running and self.nano_control.AutoApproach.OnOffGet():
            self.nano_control.AutoApproach.OnOffSet(on_off=False)
            raise RuntimeError(f"Surface not reached within {p['max_approach_time']:g} s, auto approach switched off. "
                               "Check the tip, then run it again or increase Max time.")

    @staticmethod
    def _frame_text(sa):
        return (f"center ({sa.Scan_center_x:.1f}, {sa.Scan_center_y:.1f}) nm, "
                f"size {sa.Scan_size_w:.1f} x {sa.Scan_size_h:.1f} nm")

    def do_scan(self, params, send_to_ui):
        """One scan of the frame currently set in Nanonis, with the page's Scan settings."""
        plt.close("all")
        prepare_scan(self.nano_control, self.scan_action, params, send_to_ui)
        frame = self._frame_text(self.scan_action)
        send_to_ui({"type": "log", "data": f"Scanning the current frame: {frame}..."})

        self.scan_action.perform_single_scan()
        self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)
        self._send_scan_fig(send_to_ui, panel="scan", meta=frame)
        send_to_ui({"type": "log", "data": "Scan finished."})

    def do_detect_global_prop(self, params, send_to_ui):
        """Image global properties (streaks, terraces, roughness, spots) of the last image.

        Sends the "global_prop" card: img_global_prop.terrace_labels as an image
        (nm extent, so zoom / download / cursor coordinates work),
        plus msg.metrics for the metrics box under the card.
        """
        channel = params.get("channel", 30)
        send_to_ui({"type": "log", "data": "Computing the image global properties of the last image..."})
        plt.close("all")
        # Only read the frame of the last image (for the nm axes); nothing is written to Nanonis.
        scan_region_params_update(self.scan_action, None, keep=True)
        metrics = self.scan_action.detect_img_global_properties(channel=channel, direction=1, plot_img=False)
        prop = self.scan_action.img_global_prop

        plt.close("all")
        fig, ax = plt.subplots()
        extent = [float(v) for v in prop.scan_bound]   # nm: left, right, bottom, top
        # Terrace labels: 0 = step edges / regions too small to be a terrace, 1..N = terraces.
        # ax.imshow(prop.terrace_labels, cmap="nipy_spectral", extent=extent, interpolation="nearest")
        plot_terrace_labels(prop.terrace_labels, extent=extent)

        # NaN (e.g. no terraces found) is not valid JSON for the page: send null.
        metrics = {k: (None if isinstance(v, float) and not math.isfinite(v) else v)
                   for k, v in metrics.items()}
        summary = (f"{metrics['terrace_count']} terrace(s), "
                   f"streak amplitude {metrics['streak_amplitude']:.4f}, "
                   f"{metrics['spot_count']} spot(s). Colours: terrace labels; black: step edges")
        msg = scan_result(self.scan_action, "global_prop", meta=summary)
        if msg is None:
            self._send_current_fig(send_to_ui, panel="global_prop", meta=summary)
        else:
            msg["metrics"] = metrics
            send_to_ui(msg)
        send_to_ui({"type": "log", "data": f"Global properties: {summary.split('. Colours')[0]}."})

    def _get_grid(self, params, send_to_ui):
        """The region grid for these bounds and frame size; a new one if they changed."""
        bound = (params["bound_x_min"], params["bound_x_max"],
                 params["bound_y_min"], params["bound_y_max"])
        w, h = params["scan_w"], params["scan_h"]
        if not (w > 0 and h > 0):
            raise ValueError("Width and height must be larger than 0.")
        key = (bound, w, h)
        if self.grid is None or key != self._grid_key:
            self.grid = GridScan(bound=bound, scan_size_w=w, scan_size_h=h)
            self._grid_key = key
            if len(self.grid.order) == 0:
                raise ValueError("The bounds are smaller than one frame: no region to scan.")
            send_to_ui({"type": "log", "data":
                        f"New grid: {self.grid.cols_num} x {self.grid.rows_num} = {len(self.grid.order)} regions."})
        return self.grid

    def do_grid_scan(self, params, send_to_ui):
        """Scan region after region of the grid, moving the frame each time."""
        grid = self._get_grid(params, send_to_ui)
        w, h = params["scan_w"], params["scan_h"]
        n_regions = len(grid.order)
        if params.get("restart") or grid.id >= n_regions:
            grid.reset()
            send_to_ui({"type": "log", "data": "Starting from the first region."})
        total = min(int(params.get("steps", 1)), n_regions - grid.id)
        send_to_ui({"type": "log", "data":
                    f"Scanning {total} region(s), from region {grid.id + 1} of {n_regions}..."})
        log_settings = send_to_ui   # report the scan settings once, not every step

        for step in range(1, total + 1):
            if not self.is_running:
                send_to_ui({"type": "log", "data": f"Stopped after {step - 1} of {total} scans."})
                break
            x_left, y_top = grid.next_region()           # top-left corner of the region
            center = [x_left + w / 2, y_top - h / 2]
            plt.close("all")
            prepare_scan(self.nano_control, self.scan_action, params, log_settings,
                         scan_center=center, scan_size=[w, h])
            log_settings = None
            self.scan_action.perform_single_scan()
            self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)
            self._send_scan_fig(
                send_to_ui, panel="scan", step=step, total=total,
                meta=f"region {grid.id} of {n_regions}, {self._frame_text(self.scan_action)}")

        if grid.id >= n_regions:
            send_to_ui({"type": "log", "data": "Reached the last region; the next run starts from the first."})
