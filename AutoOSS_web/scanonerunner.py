import traceback

from AutoOSS.utils.utils import tip_form_region
import numpy as np
from matplotlib import pyplot as plt

from .runner_common import BaseRunner, fig_to_data_url, make_sender

from AutoOSS.action_modules.scan_utils import *
from AutoOSS.action_modules.scan_utils import scan_region_params_update
from AutoOSS.action_modules.update_region import *
from test_param import *
from AutoOSS.action_modules.form_evaluate_tip import *
from AutoOSS.action_modules.form_tip_module import *
from AutoOSS.action_modules.property_measure_module import *

from .app_config import main_nanonis_directory   # main_nanonis_directory(): the folder Nanonis writes to

# Variables the "Test one variable" panel may change.
# Each name is passed as a keyword to scan_action.update_params().
TESTABLE_VARIABLES = (
    "Scan_speed",
    "Scan_bias",
    "Scan_current",
    "Scan_height",
    "Scan_proportional_gain",
    "Scan_time_constant",
)


class ScanOneRunner(BaseRunner):

    name = "scanone"

    def __init__(self, nano_control, scan_action, diss_action, move_action):
        super().__init__()
        self.nano_control = nano_control
        self.scan_action = scan_action
        self.diss_action = diss_action
        self.move_action = move_action

        # Latest detection results, kept so a later assembly step can reuse them
        self.mol_candidates = None
        self.mol_obs = None
        self.mol_candidates_obs = None

        # Goal coordinates uploaded from the page, shape (N, 2): x, y
        self.goal_coords = None
        self.scan_params_large = scan_params_large
        self.scan_params_small = scan_params_small

        # Region generator and molecule search are built once and then KEPT
        # between searches, so each search continues to the next grid region
        # instead of starting again at the first one.
        self.next_region_generator = None
        self.find_new_mol = None
        self._grid_key = None       # (bounds, scan_w, scan_h) the grid was built with
        self._area_limit = None     # mol_area_limit the MolSearch was built with

    # ------------------------------------------------------------------ helpers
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

    def update_next_region_generator(self, params, send_to_ui=None, force_reset=False):
        """Make sure a grid generator and MolSearch exist, reusing them when possible.

        - First call, changed bounds / frame size, or force_reset=True
              -> build a NEW GridScan (starts again at the first region).
        - Only the molecule area limits changed
              -> keep the SAME GridScan (keeps its position), rebuild MolSearch.
        - Nothing changed
              -> keep both; the next search moves on to the next region.
        """
        def log(text):
            if send_to_ui:
                send_to_ui({"type": "log", "data": text})

        bound = (
            params["bound_x_min"], params["bound_x_max"],
            params["bound_y_min"], params["bound_y_max"],
        )
        grid_key = (bound, params["scan_w"], params["scan_h"])
        mol_area_limit = [params.get("mol_min_area", 1), params.get("mol_max_area", 15)]

        new_grid = (
            force_reset
            or self.next_region_generator is None
            or grid_key != self._grid_key
        )

        if new_grid:
            self.next_region_generator = GridScan(
                bound=bound,
                scan_size_w=params["scan_w"],
                scan_size_h=params["scan_h"],
            )
            self.next_region_generator.reset()
            self._grid_key = grid_key
            log("Built a new region grid (starting from the first region).")

        if new_grid or self.find_new_mol is None or mol_area_limit != self._area_limit:
            self.find_new_mol = MolSearch(self.nano_control, self.scan_action,
                                          self.next_region_generator, self.scan_params_large,
                                          mol_area_limit)
            self._area_limit = mol_area_limit
            if not new_grid:
                log(f"Area limit changed to {mol_area_limit}; continuing on the same grid.")
        else:
            log("Continuing from the last searched region.")

        return self.find_new_mol

    # ------------------------------------------------------------------ tasks
    def do_scan(self, params, send_to_ui, meta="", step=None, total=None):
        send_to_ui({"type": "log", "data": "Performing scan..."})
        plt.close("all")
        self.scan_action.perform_single_scan()
        self._send_current_fig(send_to_ui, panel="previous", meta=meta, step=step, total=total)
        send_to_ui({"type": "log", "data": "Scan finished."})


    def do_tipform(self, params, send_to_ui):
        send_to_ui({"type": "log", "data": "Performing tip forming..."})
        plt.close("all")
        tip_form_center = params.get("tip_form_center")
        tip_form_radius = params.get("tip_form_radius")
        tip_form_number = params.get("tip_form_number")

        if not tip_form_center or len(tip_form_center) == 0:
            raise ValueError("Tip form center is empty, e.g. [[-300, -300], [-300, 300]].")
        if tip_form_radius is None or tip_form_number is None:
            raise ValueError("Tip form radius and number are required.")

        if tip_form_number < 1:
            raise ValueError("Tip form number must be at least 1.")

        send_to_ui({"type": "log",
                    "data": f"Tip forming: {tip_form_number} times, radius {tip_form_radius} nm, regions {tip_form_center}"})
        plt.close("all")
        for i in range(tip_form_number):
            send_to_ui({"type": "log", "data": f"Tip forming iteration {i + 1}/{tip_form_number}..."})
            tip_form_action(self.nano_control, tip_form_region_candidates=tip_form_center, tip_form_len_nm=tip_form_radius)

        send_to_ui({"type": "log", "data": "Tip forming finished."})

    def do_detect(self, params, send_to_ui):
        mol_area_limit = [params.get("mol_min_area", 1), params.get("mol_max_area", 15)]
        channel = params.get("channel", 30)
        send_to_ui({"type": "log",
                    "data": f"Detecting molecules (area limit={mol_area_limit})..."})
        plt.close("all")
        mol_candidates, mol_obs, mol_candidates_obs = self.scan_action.detect_molecules_from_contours(
            channel=channel, direction=1, mode='large', mol_area_limit=mol_area_limit)

        self.mol_candidates = mol_candidates
        self.mol_obs = mol_obs
        self.mol_candidates_obs = mol_candidates_obs

        try:
            n = len(mol_candidates)
        except TypeError:
            n = "?"
        self._send_current_fig(send_to_ui, panel="assignment", meta=f"{n} molecules")
        send_to_ui({"type": "log", "data": f"Detection finished: {n} molecule candidates."})

    def do_search(self, params, send_to_ui):
        """Find `mol_number` new molecules, zooming in on each one."""
        mol_number = max(1, int(params.get("mol_number", 1)))

        # Reuse the existing grid unless the region changed or a reset was asked for
        self.update_next_region_generator(
            params, send_to_ui, force_reset=bool(params.get("reset_region", False)))

        for i in range(1, mol_number + 1):
            if not self.is_running:
                send_to_ui({"type": "log", "data": "Search stopped by user."})
                return

            send_to_ui({"type": "log",
                        "data": f"Searching for new molecule {i}/{mol_number}..."})
            plt.close("all")

            try:
                mol_pos = self.find_new_mol.update_next_mol_pos()
            except Exception as e:
                raise RuntimeError(
                    f"Could not find a new molecule (search failed after repeated tries): {e}"
                ) from e

            if mol_pos is None:
                raise RuntimeError("Molecule search returned no position.")

            send_to_ui({"type": "log", "data": f"Molecule found at {mol_pos}. Zooming in..."})
            scan_region_params_update(self.nano_control, self.scan_action,
                                      scan_params_default=self.scan_params_small, scan_center=mol_pos)
            self.scan_action.perform_single_scan()
            self._send_current_fig(send_to_ui, panel="search",
                                   meta=f"molecule at {mol_pos}",
                                   step=i, total=mol_number)

        send_to_ui({"type": "log", "data": "Search finished."})

    def do_reset_region(self, params, send_to_ui):
        """Throw away the current grid so the next search starts from the first region."""
        self.update_next_region_generator(params, send_to_ui, force_reset=True)

    def do_test_one_variable(self, params, send_to_ui):
        """Scan once for every value in the list, changing one scan parameter."""
        variable = params.get("scan_variable")
        values = params.get("scan_variable_values") or []

        if variable not in TESTABLE_VARIABLES:
            raise ValueError(f"Unknown scan variable '{variable}'. "
                             f"Choose one of: {', '.join(TESTABLE_VARIABLES)}")
        if len(values) == 0:
            raise ValueError(f"No values given for {variable}.")

        total = len(values)
        send_to_ui({"type": "log",
                    "data": f"Testing {variable} with {total} values: {values}"})

        for i, value in enumerate(values, start=1):
            if not self.is_running:
                send_to_ui({"type": "log", "data": "Test stopped by user."})
                return

            send_to_ui({"type": "log", "data": f"[{i}/{total}] Setting {variable} = {value}"})
            self.scan_action.update_params(**{variable: value})
            self.do_scan(params, send_to_ui,
                         meta=f"{variable} = {value}", step=i, total=total)

        send_to_ui({"type": "log", "data": f"Finished testing {variable}."})

    # ------------------------------------------------------------------ entry
    TASKS = {
        "scan": "do_scan",
        "detect": "do_detect",
        "search": "do_search",
        "tipform": "do_tipform",
        "reset_region": "do_reset_region",
        "test_one_variable": "do_test_one_variable",
    }

    def run_process(self, params, websocket, loop):
        send_to_ui = make_sender(websocket, loop)
        task = params.get("task", "scan")

        try:
            method_name = self.TASKS.get(task)
            if method_name is None:
                raise ValueError(f"Unknown task '{task}'")
            getattr(self, method_name)(params, send_to_ui)

            if self.is_running:
                send_to_ui({"type": "status", "status": "completed",
                            "message": f"{task} completed successfully!"})
            else:
                send_to_ui({"type": "status", "status": "stopped",
                            "message": f"{task} stopped."})

        except Exception as e:
            traceback.print_exc()
            send_to_ui({"type": "error", "data": f"{type(e).__name__}: {e}"})
        finally:
            self.is_running = False
            self.owner = None
