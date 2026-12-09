import ast
import re
import traceback

from AutoOSS.action_modules.assem_module.assem_utils import update_mols_category
import numpy as np
from matplotlib import pyplot as plt

from .runner_common import (BaseRunner, apply_mol_selection, detection_result, fig_to_data_url, scan_result,
                           make_sender, prepare_scan, store_detection)
from AutoOSS.action_modules.scan_utils import *

from test_param import *
# from AutoOSS.action_modules.assem_module.move_utils import perform_move_action


from .app_config import main_nanonis_directory   # main_nanonis_directory(): the folder Nanonis writes to


class AssemRunner(BaseRunner):

    name = "assem"

    def __init__(self, nano_control, scan_action, move_action):
        super().__init__()
        self.nano_control = nano_control
        self.scan_action = scan_action
        self.move_action = move_action

        # Latest detection results, kept so a later assembly step can reuse them
        self.mol_candidates = None
        self.mol_obs = None
        self.mol_candidates_obs = None
        self.detected_mol_candidates = None   # the detector's own split (see store_detection)
        self.detected_mol_obs = None

        # Goal coordinates uploaded from the page, shape (N, 2): x, y
        self.goal_coords = None

    # ------------------------------------------------------------------ helpers
    def _send_current_fig(self, send_to_ui, panel, meta=""):
        """Send the current matplotlib figure (if any) to a result panel."""
        fig = plt.gcf()
        if fig.get_axes():  # only if a plot was actually drawn
            send_to_ui({
                "type": "result",
                "panel": panel,
                "meta": meta,
                "image": fig_to_data_url(fig),
            })
        else:
            send_to_ui({"type": "log", "data": f"No figure was produced for '{panel}'."})
        plt.close("all")

    def _send_scan_fig(self, send_to_ui, panel, meta=""):
        """Send the scan image with its frame in nm (msg.extent), so the page shows
        the coordinates under the cursor; a plain figure if the frame is unknown."""
        msg = scan_result(self.scan_action, panel, meta)
        if msg is None:
            self._send_current_fig(send_to_ui, panel=panel, meta=meta)
        else:
            send_to_ui(msg)

    def _send_detection_fig(self, send_to_ui, meta=""):
        """Send the detection figure plus the molecule coordinates, so the page
        can let the user hover over and select molecules on the image."""
        msg = detection_result(self.scan_action, "detection", meta,
                               molecules=self.mol_candidates, obstacles=self.mol_obs)
        if msg is None:
            self._send_current_fig(send_to_ui, panel="detection", meta=meta)
        else:
            send_to_ui(msg)

    @staticmethod
    def parse_coordinates(text):
        """Parse a Python-style coordinate array or rows of x/y values."""
        try:
            parsed = np.asarray(ast.literal_eval(text.strip()), dtype=float)
            if parsed.ndim == 1 and parsed.size == 2:
                parsed = parsed.reshape(1, 2)
            if parsed.ndim == 2 and parsed.shape[1] >= 2:
                return parsed[:, :2]
        except (ValueError, SyntaxError, TypeError, MemoryError):
            pass

        # Also accept .dat files containing one x/y pair per row. Separators
        # may be commas, semicolons, tabs, or spaces; comments are ignored.
        coords = []
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            parts = [p for p in re.split(r"[,\s;]+", line) if p]
            try:
                x, y = float(parts[0]), float(parts[1])
            except (ValueError, IndexError):
                continue
            coords.append((x, y))
        if not coords:
            raise ValueError("No x, y coordinates found in the file.")
        return np.array(coords)

    # ------------------------------------------------------------------ tasks
    def do_upload_goal(self, params, send_to_ui):
        filename = params.get("goal_filename", "goal file")
        self.goal_coords = self.parse_coordinates(params.get("goal_content", ""))
        n = len(self.goal_coords)
        send_to_ui({"type": "log", "data": f"Loaded {n} goal coordinates from {filename}."})

        plt.close("all")
        fig, ax = plt.subplots(figsize=(4, 4))
        ax.scatter(self.goal_coords[:, 0], self.goal_coords[:, 1], s=30)
        ax.set_aspect("equal", adjustable="datalim")
        ax.set_xlabel("x")
        ax.set_ylabel("y")
        ax.set_title("Goal")
        self._send_current_fig(send_to_ui, panel="goal", meta=f"{filename} · {n} points")

    def do_scan(self, params, send_to_ui):
        send_to_ui({"type": "log", "data": "Performing single scan..."})
        plt.close("all")
        prepare_scan(self.nano_control, self.scan_action, params, send_to_ui)   # page's Scan settings

        self.scan_action.perform_single_scan()
        self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)
        self._send_scan_fig(send_to_ui, panel="scan")   # "Initial image" card
        send_to_ui({"type": "log", "data": "Scan finished."})

    def do_detect(self, params, send_to_ui):
        mol_area_limit = [params.get("mol_min_area"), params.get("mol_max_area")]
        channel = params.get("channel", 30)
        send_to_ui({"type": "log",
                    "data": f"Detecting molecules (channel={channel}, area limit={mol_area_limit})..."})
        plt.close("all")
        mol_candidates, mol_obs, mol_candidates_obs = self.scan_action.detect_molecules_from_contours(
            channel=channel, direction=1, mode='large', mol_area_limit=mol_area_limit)

        store_detection(self, mol_candidates, mol_obs, mol_candidates_obs)

        try:
            n = len(mol_candidates)
        except TypeError:
            n = "?"
        self._send_detection_fig(send_to_ui, meta=f"{n} molecules, {len(mol_obs)} obstacles")  # selectable
        send_to_ui({"type": "log", "data": f"Detection finished: {n} molecule candidates."})

    def do_apply_selection(self, params, send_to_ui):
        """Selected items -> mol_candidates, the rest -> mol_obs (see runner_common).
        Assignment then uses these mol_candidates."""
        apply_mol_selection(self, params, send_to_ui)


    def do_assign(self, params, send_to_ui):
        if self.mol_candidates is None:
            send_to_ui({"type": "error", "data": "No detection results available. Please run a scan and detect molecules first."})
            return
        if self.goal_coords is None:
            send_to_ui({"type": "error", "data": "No goal coordinates uploaded. Please upload a goal file first."})
            return

        send_to_ui({"type": "log", "data": "Assigning molecules to goal coordinates..."})
        plt.close("all")
        self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)

        all_mols_nm = self.mol_candidates
        design_mols_nm = self.goal_coords + np.array([self.scan_action.Scan_center_x, self.scan_action.Scan_center_y])  # shift goal to scan center

        self.remaining_mols, self.remaining_targets, self.targets_done, self.atoms_assigned_order, self.design_assigned_order, self.static_obs = update_mols_category(all_mols_nm, design_mols_nm, dist_threshold=0.5)

        plt.scatter(self.atoms_assigned_order[:, 0], self.atoms_assigned_order[:, 1], s=30, c='green', label='Assigned')
        for id, mol in enumerate(self.atoms_assigned_order):
            plt.annotate(str(id), (mol[0], mol[1]), color='green', fontsize=8, ha='center', va='center')
            plt.annotate(str(id), (self.design_assigned_order[id][0], self.design_assigned_order[id][1]), color='red', fontsize=8, ha='center', va='center')
        plt.scatter(self.design_assigned_order[:, 0], self.design_assigned_order[:, 1], s=30, c='red', label='Goal')

        self._send_current_fig(send_to_ui, panel="assignment", meta=f"{len(self.atoms_assigned_order)} assigned, {len(self.remaining_mols)} remaining, {len(self.remaining_targets)} unassigned targets")

        send_to_ui({"type": "log", "data": "Assignment finished."})

    def do_planpath(self, params, send_to_ui):
        if self.atoms_assigned_order is None or self.design_assigned_order is None:
            send_to_ui({"type": "error", "data": "No assignment results available. Please run a scan, detect molecules, and assign them first."})
            return

        send_to_ui({"type": "log", "data": "Planning paths for assigned molecules..."})
        plt.close("all")
        self.targets_done=[]

        # Here you would implement the path planning logic.
        # For demonstration, let's just plot the assigned molecules and their goals.
        plt.scatter(self.atoms_assigned_order[:, 0], self.atoms_assigned_order[:, 1], s=30, c='green', label='Assigned')
        for id, mol in enumerate(self.atoms_assigned_order):
            plt.annotate(str(id), (mol[0], mol[1]), color='green', fontsize=8, ha='center', va='center')
            plt.annotate(str(id), (self.design_assigned_order[id][0], self.design_assigned_order[id][1]), color='red', fontsize=8, ha='center', va='center')
            plt.plot([mol[0], self.design_assigned_order[id][0]], [mol[1], self.design_assigned_order[id][1]], 'k--', linewidth=0.5)
        plt.scatter(self.design_assigned_order[:, 0], self.design_assigned_order[:, 1], s=30, c='red', label='Goal')

        self._send_current_fig(send_to_ui, panel="planpath", meta=f"Planned paths for {len(self.atoms_assigned_order)} molecules")

        send_to_ui({"type": "log", "data": "Path planning finished."})

    def do_assem(self, params, send_to_ui):
        if self.atoms_assigned_order is None or self.design_assigned_order is None:
            send_to_ui({"type": "error", "data": "No assignment results available. Please run a scan, detect molecules, and assign them first."})
            return

        send_to_ui({"type": "log", "data": "Starting assembly process..."})
        plt.close("all")

        for i in range(len(self.atoms_assigned_order)):

            move_tip_start_x, move_tip_start_y = self.atoms_assigned_order[i][0], self.atoms_assigned_order[i][1]

            move_tip_end_x, move_tip_end_y = self.design_assigned_order[i][0], self.design_assigned_order[i][1]
            
            self.remaining_mols=[mol for mol in self.remaining_mols if mol != self.atoms_assigned_order[i].tolist()]
            self.remaining_targets=[target for target in self.remaining_targets if target != self.design_assigned_order[i].tolist()]
            
            
            self.fixed_obs=[]
            dy_obs_pos = self.remaining_mols + self.targets_done + self.fixed_obs + self.static_obs
            dy_obs_r=[3]*len(dy_obs_pos)
            dy_obs=[[dy_obs_pos[j][0], dy_obs_pos[j][1], dy_obs_r[j]] for j in range(len(dy_obs_pos))]
            
        
        # Perform move action
        
            perform_move_action(self.nano_control,move_tip_start_x, move_tip_start_y, move_tip_end_x, move_tip_end_y, dy_obs, self.remaining_mols, self.remaining_targets)

            # Here you would implement the assembly logic.
            # For demonstration, let's just log the start of the assembly.
            send_to_ui({"type": "log", "data": f"Assembly started for {len(self.atoms_assigned_order)} molecules."})

            # After assembly, you might want to update the UI with the final state.
            self._send_current_fig(send_to_ui, panel="assem", meta=f"Assembly in progress for {len(self.atoms_assigned_order)} molecules")

            send_to_ui({"type": "log", "data": "Assembly process finished."})


    def do_scannext(self, params, send_to_ui):
        send_to_ui({"type": "log", "data": "Performing next scan..."})
        plt.close("all")
        prepare_scan(self.nano_control, self.scan_action, params, send_to_ui)   # page's Scan settings

        self.scan_action.perform_single_scan()
        self.scan_action.get_scan_img(channel=params.get("channel", 30), direction=1)
        self._send_scan_fig(send_to_ui, panel="scannext")   # "Initial image" card
        send_to_ui({"type": "log", "data": "Next scan finished."})


    # ------------------------------------------------------------------ entry
    def run_process(self, params, websocket, loop):
        send_to_ui = make_sender(websocket, loop)
        task = params.get("task", "assem")

        try:
            if task == "scan":
                self.do_scan(params, send_to_ui)
            elif task == "detect":
                self.do_detect(params, send_to_ui)
            elif task == "apply_selection":
                self.do_apply_selection(params, send_to_ui)
            elif task == "upload_goal":
                self.do_upload_goal(params, send_to_ui)
            elif task == "assign":
                self.do_assign(params, send_to_ui)
            elif task == "planpath":
                self.do_planpath(params, send_to_ui)
            elif task == "assem":
                self.do_assem(params, send_to_ui)
            elif task == "scannext":
                self.do_scannext(params, send_to_ui)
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
