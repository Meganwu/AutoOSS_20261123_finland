import ast
import re

from AutoOSS.action_modules.assem_module.assem_utils import update_mols_category
import numpy as np
from matplotlib import pyplot as plt

from .runner_common import BaseRunner
from AutoOSS.action_modules.action_utils import *

from test_param import *
from AutoOSS.action_modules.assem_module.move_utils import perform_move_action


from .app_config import main_nanonis_directory   # main_nanonis_directory(): the folder Nanonis writes to


class AssemRunner(BaseRunner):

    """Assemble page. Tasks (params["task"]), each its own button:

        upload_goal      goal coordinates (pasted or .dat)      -> "goal" card
        scan             initial image                          -> "scan" card
        detect           molecules on that image                -> "detection" card   (BaseRunner)
        apply_selection  use the molecules picked on the page                          (BaseRunner)
        assign           molecule -> goal site                  -> "assignment" card
        planpath         paths for the assigned molecules       -> "planpath" card
        assem            move the molecules                     -> "assem" card
        scannext         image after assembly                   -> "scannext" card
    """

    name = "assem"
    TASKS = {
        "upload_goal": "do_upload_goal",
        "scan": "do_scan",
        "detect": "do_detect",
        "apply_selection": "do_apply_selection",
        "assign": "do_assign",
        "planpath": "do_planpath",
        "assem": "do_assem",
        "scannext": "do_scannext",
    }
    DEFAULT_TASK = "assem"

    def __init__(self, nano_control, scan_action, move_action):
        super().__init__()
        self.nano_control = nano_control
        self.scan_action = scan_action
        self.move_action = move_action

        # Goal coordinates uploaded from the page, shape (N, 2): x, y
        self.goal_coords = None

    # ------------------------------------------------------------------ helpers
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
        self.scan_and_send(params, send_to_ui, panel="scan", label="Scan")   # "Initial image" card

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

        all_mols_nm = np.array(self.mol_candidates)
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
        self.scan_and_send(params, send_to_ui, panel="scannext", label="Scan after assembly")
