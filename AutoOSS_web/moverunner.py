from matplotlib import pyplot as plt

from . import app_config   # main_nanonis_directory(): where Nanonis writes; data_directory(): results
from .runner_common import BaseRunner


class MoveRunner(BaseRunner):
    """Move page. Tasks (params["task"]), each its own button:

        scan             image before the move                  -> "scan" card
        detect           molecules on that image                -> "detection" card   (BaseRunner)
        apply_selection  use the molecules picked on the page                          (BaseRunner)
        move             move-current search along the tip path -> "signal" card
        scannext         image after the move                   -> "scannext" card

    A request without a task runs "move" (what the page's Start button always did).
    """

    name = "move"
    TASKS = {
        "scan": "do_scan",
        "detect": "do_detect",
        "apply_selection": "do_apply_selection",
        "move": "do_move",
        "scannext": "do_scannext",
    }
    DEFAULT_TASK = "move"

    # The current search's settings: the tested values this runner has always used.
    # The page's Manipulation fields (move_bias, move_current, ...) are not used yet.
    MOVE_SEARCH = dict(move_bias_start=1.0,        # V
                       move_current_start=0.01,    # nA
                       move_current_step=0.01,     # nA
                       move_current_num=12)        # steps

    def __init__(self, nano_control, scan_action, move_action):
        super().__init__()
        self.nano_control = nano_control
        self.scan_action = scan_action
        self.move_action = move_action

    def do_scan(self, params, send_to_ui):
        self.scan_and_send(params, send_to_ui, panel="scan", label="Scan before the move")

    def do_scannext(self, params, send_to_ui):
        self.scan_and_send(params, send_to_ui, panel="scannext", label="Scan after the move")

    def do_move(self, params, send_to_ui):
        """Move-current search along the page's tip path (start -> end), with the
        settings in MOVE_SEARCH."""
        ma = self.move_action
        plt.close("all")

        ma.Move_from_ref = False
        ma.Move_tip_start_x = params.get("tip_start_x", -15)
        ma.Move_tip_start_y = params.get("tip_start_y", -15)
        ma.Move_tip_end_x = params.get("tip_end_x", 15)
        ma.Move_tip_end_y = params.get("tip_end_y", 15)

        s = self.MOVE_SEARCH
        path = (f"({ma.Move_tip_start_x}, {ma.Move_tip_start_y}) -> "
                f"({ma.Move_tip_end_x}, {ma.Move_tip_end_y}) nm")
        last = s["move_current_start"] + s["move_current_step"] * (s["move_current_num"] - 1)
        send_to_ui({"type": "log", "data":
                    f"Move-current search {path}: bias {s['move_bias_start']} V, current "
                    f"{s['move_current_start']} to {last:g} nA in {s['move_current_num']} steps..."})

        ma.perform_move_params_current_search(
            save_name="aaa_web_text",
            save_folder=app_config.data_directory(),   # results: the user's folder
            plot_signal=True,
            plot_show=False,
            main_nanonis_directory=app_config.main_nanonis_directory(),   # read: where Nanonis wrote the .dat
            **s,
        )

        self._send_current_fig(send_to_ui, panel="signal", meta=path)
        send_to_ui({"type": "log", "data": "Move-current search finished."})
