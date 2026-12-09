import traceback

from matplotlib import pyplot as plt

from AutoOSS.action_modules.update_region import *   # GridScan, ...
from AutoOSS.action_modules.scan_utils import *      # scan_region_params_update, ...
from test_param import *

from .app_config import main_nanonis_directory   # main_nanonis_directory(): the folder Nanonis writes to
from .runner_common import (BaseRunner, apply_mol_selection, detection_result, fig_to_data_url, scan_result,
                           make_sender, prepare_scan, store_detection)


class ScanRunner(BaseRunner):

    name = "scan"

    def __init__(self, nano_control, scan_action):
        super().__init__()
        self.nano_control = nano_control
        self.scan_action = scan_action

        # Grid of regions for the repeated scan. Kept between runs, so the next
        # "Start scan" continues where the last one stopped.
        self.grid = None
        self._grid_key = None


    def _send_current_fig(self, send_to_ui, panel, meta="", step=None, total=None):
        """Send the current matplotlib figure (if any) to a result panel."""
        fig = plt.gcf()
        if fig.get_axes():  # only if a plot was actually drawn
            msg = {
                "type": "result",
                "panel": panel,
                "meta": meta,
                "image": fig_to_data_url(fig),
            }
            if step is not None:
                msg["step"] = step
            if total is not None:
                msg["total"] = total
            send_to_ui(msg)
        else:
            send_to_ui({"type": "log", "data": f"No figure was produced for '{panel}'."})
        plt.close("all")


    def _send_scan_fig(self, send_to_ui, panel, meta="", step=None, total=None):
        """Send the scan image with its frame in nm (msg.extent), so the page shows
        the coordinates under the cursor; a plain figure if the frame is unknown."""
        msg = scan_result(self.scan_action, panel, meta)
        if msg is None:
            self._send_current_fig(send_to_ui, panel, meta=meta, step=step, total=total)
            return
        if step is not None:
            msg["step"] = step
        if total is not None:
            msg["total"] = total
        send_to_ui(msg)


    @staticmethod
    def _frame_text(sa):
        return (f"center ({sa.Scan_center_x:.1f}, {sa.Scan_center_y:.1f}) nm, "
                f"size {sa.Scan_size_w:.1f} x {sa.Scan_size_h:.1f} nm")

    def do_scan(self, send_to_ui, params):
        """One scan of the frame currently set in Nanonis, with the page's Scan settings."""
        plt.close("all")
        prepare_scan(self.nano_control, self.scan_action, params, send_to_ui)
        frame = self._frame_text(self.scan_action)
        send_to_ui({"type": "log", "data": f"Scanning the current frame: {frame}..."})

        self.scan_action.perform_single_scan()
        self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)
        self._send_scan_fig(send_to_ui, panel="scan", meta=frame)
        send_to_ui({"type": "log", "data": "Scan finished."})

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

    def do_grid_scan(self, send_to_ui, params):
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


    def do_detect(self, send_to_ui, params):
        mol_area_limit = [params.get("mol_min_area"), params.get("mol_max_area")]
        channel = params.get("channel", 30)
        send_to_ui({"type": "log",
                    "data": f"Detecting molecules (channel={channel}, area limit={mol_area_limit})..."})
        plt.close("all")
        # Only read the frame of the last image (for the nm axes); detection changes nothing in Nanonis.
        scan_region_params_update(self.nano_control, self.scan_action, None, keep=True)
        mol_candidates, mol_obs, mol_candidates_obs = self.scan_action.detect_molecules_from_contours(
            channel=channel, direction=1, mode='large', mol_area_limit=mol_area_limit)

        store_detection(self, mol_candidates, mol_obs, mol_candidates_obs)

        try:
            n = len(mol_candidates)
        except TypeError:
            n = "?"
        meta = f"{n} molecules, {len(mol_obs)} obstacles"
        msg = detection_result(self.scan_action, "detection", meta,
                               molecules=mol_candidates, obstacles=mol_obs)
        if msg is None:   # no figure or frame to pick from: plain image
            self._send_current_fig(send_to_ui, panel="detection", meta=meta)
        else:
            send_to_ui(msg)
        send_to_ui({"type": "log", "data": f"Detection finished: {n} molecule candidates."})

    def do_apply_selection(self, send_to_ui, params):
        """Selected items -> mol_candidates, the rest -> mol_obs (see runner_common)."""
        apply_mol_selection(self, params, send_to_ui)



    def run_process(self, params, websocket, loop):
        send_to_ui = make_sender(websocket, loop)
        task = params.get("task")

        try:
            if task == "scan":
                self.do_scan(send_to_ui, params)
            elif task == "grid_scan":
                self.do_grid_scan(send_to_ui, params)
            elif task == "detect":
                self.do_detect(send_to_ui, params)
            elif task == "apply_selection":
                self.do_apply_selection(send_to_ui, params)

            else:
                raise ValueError(f"Unknown task '{task}'")

            if self.is_running:
                send_to_ui({"type": "status", "status": "completed",
                            "message": f"{task.capitalize()} completed successfully!"})
            else:
                send_to_ui({"type": "status", "status": "stopped",
                            "message": f"{task.capitalize()} stopped."})

        except Exception as e:
            traceback.print_exc()
            send_to_ui({"type": "error", "data": f"{type(e).__name__}: {e}"})
        finally:
            self.is_running = False
            self.owner = None
