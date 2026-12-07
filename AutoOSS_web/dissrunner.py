import traceback

from matplotlib import pyplot as plt

from .app_config import main_nanonis_directory   # main_nanonis_directory(): the folder Nanonis writes to
from .runner_common import BaseRunner, fig_to_data_url, make_sender


class DissRunner(BaseRunner):

    name = "diss"

    def __init__(self, nano_control, diss_action):
        super().__init__()
        self.nano_control = nano_control
        self.diss_action = diss_action

    def run_process(self, params, websocket, loop):
        send_to_ui = make_sender(websocket, loop)

        try:
            send_to_ui({"type": "log", "data": "Initializing diss search..."})

            # NOTE: these are your tested values, not the page's inputs.
            # The page's Move/Drop fields are not used yet (see the reply).
            plt.close("all")

            self.diss_action.Diss_tip_x = params.get("Diss_tip_x", -15)
            self.diss_action.Diss_tip_y = params.get("Diss_tip_y", -15)
            self.diss_action.Diss_bias = params.get("Diss_bias", 3.0)
            self.Diss_save_name = 'diss_web_text'
       

            self.diss_action.perform_single_diss()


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
                            "message": "Diss routine completed successfully!"})
            else:
                send_to_ui({"type": "status", "status": "stopped",
                            "message": "Diss stopped (the current search finished first)."})

        except Exception as e:
            traceback.print_exc()
            send_to_ui({"type": "error", "data": f"{type(e).__name__}: {e}"})
        finally:
            self.is_running = False
            self.owner = None
