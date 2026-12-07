import traceback

from matplotlib import pyplot as plt

from . import app_config   # main_nanonis_directory(): where Nanonis writes; data_directory(): results
from .runner_common import BaseRunner, fig_to_data_url, make_sender


class MoveRunner(BaseRunner):

    name = "move"

    def __init__(self, nano_control, move_action):
        super().__init__()
        self.nano_control = nano_control
        self.move_action = move_action

    def run_process(self, params, websocket, loop):
        send_to_ui = make_sender(websocket, loop)

        try:
            send_to_ui({"type": "log", "data": "Initializing move current search..."})

            # NOTE: these are your tested values, not the page's inputs.
            # The page's Move/Drop fields are not used yet (see the reply).
            plt.close("all")
            self.move_action.Move_from_ref = False
            self.move_action.Move_tip_start_x = params.get("tip_start_x", -15)
            self.move_action.Move_tip_start_y = params.get("tip_start_y", -15)
            self.move_action.Move_tip_end_x = params.get("tip_end_x", 15)
            self.move_action.Move_tip_end_y = params.get("tip_end_y", 15)
            self.move_action.perform_move_params_current_search(
                save_name="aaa_web_text",
                save_folder=app_config.data_directory(),   # results: the user's folder
                move_bias_start=1.0,
                move_current_start=0.01,
                move_current_step=0.01,
                move_current_num=12,
                plot_signal=True,
                plot_show=False,
                main_nanonis_directory=app_config.main_nanonis_directory(),   # read: where Nanonis wrote the .dat
            )

            # Send the signal plot to the "Line profile (move)" panel
            fig = plt.gcf()
            if fig.get_axes():   # only if a plot was actually drawn
                send_to_ui({
                    "type": "result",
                    "panel": "line_profile_move",
                    "step": 1,
                    "x": params.get("tip_start_x", -15),
                    "y": params.get("tip_start_y", -15),
                    "image": fig_to_data_url(fig),
                })
            plt.close("all")

            if self.is_running:
                send_to_ui({"type": "status", "status": "completed",
                            "message": "Move routine completed successfully!"})
            else:
                send_to_ui({"type": "status", "status": "stopped",
                            "message": "Move stopped (the current search finished first)."})

        except Exception as e:
            traceback.print_exc()
            send_to_ui({"type": "error", "data": f"{type(e).__name__}: {e}"})
        finally:
            self.is_running = False
            self.owner = None
