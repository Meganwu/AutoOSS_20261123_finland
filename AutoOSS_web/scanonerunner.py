from AutoOSS.utils.utils import tip_form_region
import numpy as np
from matplotlib import pyplot as plt

from .runner_common import BaseRunner, store_detection

from AutoOSS.action_modules.scan_utils import *
from AutoOSS.action_modules.scan_utils import scan_region_params_update
from AutoOSS.action_modules.update_region import *
from test_param import *
from AutoOSS.action_modules.form_evaluate_tip import *
from AutoOSS.action_modules.form_tip_module import *
from AutoOSS.action_modules.property_measure_module import *
import time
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


class SearchStopped(Exception):
    """Raised from the MolSearch callbacks when the user presses Stop."""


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
        self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)
        self._send_scan_fig(send_to_ui, panel="scan_large", meta=meta, step=step, total=total)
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
            time.sleep(5)  # Wait a bit (5s) before the next iteration
        send_to_ui({"type": "log", "data": "Tip forming finished."})

    def do_detect(self, params, send_to_ui, mode="large", panel="detect_large"):
        mol_area_limit = [params.get("mol_min_area", 1), params.get("mol_max_area", 15)]
        channel = params.get("channel", 30)
        send_to_ui({"type": "log",
                    "data": f"Detecting molecules ({mode}, area limit={mol_area_limit})..."})
        plt.close("all")
        # Only read the frame of the last image (for the nm axes); nothing is written to Nanonis.
        scan_region_params_update(self.nano_control, self.scan_action, None, keep=True)
        mol_candidates, mol_obs, mol_candidates_obs = self.scan_action.detect_molecules_from_contours(
            channel=channel, direction=1, mode=mode, mol_area_limit=mol_area_limit, plot_img=False)
        store_detection(self, mol_candidates, mol_obs, mol_candidates_obs)

        n = len(mol_candidates)
        self._send_detection_fig(send_to_ui, panel=panel, meta=f"{n} molecules, {len(mol_obs)} obstacles")
        send_to_ui({"type": "log", "data": f"Detection finished: {n} molecule candidates."})

    def _scan_with_preset(self, params, send_to_ui, preset, panel, label):
        """Scan the current frame center with a fixed preset (large or small)."""
        plt.close("all")
        scan_region_params_update(self.nano_control, self.scan_action,
                                  scan_params_default=preset, keep=True)
        send_to_ui({"type": "log", "data": f"{label}..."})
        self.scan_action.perform_single_scan()
        self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)
        self._send_scan_fig(send_to_ui, panel=panel)
        send_to_ui({"type": "log", "data": f"{label} finished."})

    def do_scan_large(self, params, send_to_ui):
        self._scan_with_preset(params, send_to_ui, self.scan_params_large, "scan_large", "Scan large")

    def do_scan_small(self, params, send_to_ui):
        self._scan_with_preset(params, send_to_ui, self.scan_params_small, "scan_small", "Scan small")

    def do_detect_large(self, params, send_to_ui):
        self.do_detect(params, send_to_ui, mode="large", panel="detect_large")

    def do_detect_small(self, params, send_to_ui):
        self.do_detect(params, send_to_ui, mode="small", panel="detect_small")

    def _search_callbacks(self, send_to_ui, i, mol_number):
        """Callbacks for MolSearch: show every large scan and its detection
        on the page while it looks for molecules."""
        def on_scan(region):
            if not self.is_running:
                raise SearchStopped()
            x, y = (round(float(v), 1) for v in region)
            send_to_ui({"type": "log", "data": f"Large scan at ({x}, {y}) nm finished; detecting..."})
            self.scan_action.get_scan_img(channel=30, direction=1)
            self._send_scan_fig(send_to_ui, panel="scan_large", meta=f"region ({x}, {y}) nm")
            plt.close("all")

        def on_detect(region, mol_candidates, mol_obs, mol_candidates_obs):
            store_detection(self, mol_candidates, mol_obs, mol_candidates_obs)
            n = len(mol_candidates)
            self._send_detection_fig(send_to_ui, panel="detect_large",
                                     meta=f"{n} molecules, {len(mol_obs)} obstacles")
            plt.close("all")
            send_to_ui({"type": "log",
                        "data": f"Found {n} molecule(s) in this region." if n
                        else "No molecules in this region; moving to the next one."})
            if not self.is_running:
                raise SearchStopped()

        return on_scan, on_detect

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

            on_scan, on_detect = self._search_callbacks(send_to_ui, i, mol_number)
            try:
                mol_pos = self.find_new_mol.update_next_mol_pos(on_scan=on_scan, on_detect=on_detect)
            except SearchStopped:
                send_to_ui({"type": "log", "data": "Search stopped by user."})
                return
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
            self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)
            self._send_scan_fig(send_to_ui, panel="scan_small",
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
        "apply_selection": "do_apply_selection",
        "scan_large": "do_scan_large",
        "detect_large": "do_detect_large",
        "scan_small": "do_scan_small",
        "detect_small": "do_detect_small",
        "search": "do_search",
        "tipform": "do_tipform",
        "reset_region": "do_reset_region",
        "test_one_variable": "do_test_one_variable",
    }
    DEFAULT_TASK = "scan"
    # do_detect is this page's own (results go to the "assignment" card, no picking),
    # so it replaces BaseRunner.do_detect.
