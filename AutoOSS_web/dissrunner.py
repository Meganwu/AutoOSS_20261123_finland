from matplotlib import pyplot as plt

from .runner_common import BaseRunner


class DissRunner(BaseRunner):
    """Dissociate page. Tasks (params["task"]), each its own button:

        scan             image before dissociation           -> "scan" card
        detect           molecules on that image             -> "detection" card   (BaseRunner)
        apply_selection  use the molecules picked on the page                       (BaseRunner)
        diss             bias spectroscopy at the tip spot   -> "signal" card
        scannext         image after dissociation            -> "scannext" card

    A request without a task runs "diss" (what the page's Start button always did).
    """

    name = "diss"
    TASKS = {
        "scan": "do_scan",
        "detect": "do_detect",
        "apply_selection": "do_apply_selection",
        "diss": "do_diss",
        "scannext": "do_scannext",
    }
    DEFAULT_TASK = "diss"

    def __init__(self, nano_control, scan_action, diss_action):
        super().__init__()
        self.nano_control = nano_control
        self.scan_action = scan_action
        self.diss_action = diss_action

    def do_scan(self, params, send_to_ui):
        self.scan_and_send(params, send_to_ui, panel="scan", label="Scan before dissociation")

    def do_scannext(self, params, send_to_ui):
        self.scan_and_send(params, send_to_ui, panel="scannext", label="Scan after dissociation")

    def do_diss(self, params, send_to_ui):
        """One bias-spectroscopy dissociation at the tip spot.

        The pulse values are the ones this runner has always used: the tip spot
        from Diss_tip_x / Diss_tip_y and the bias from "Diss_bias" (3.0 V if not
        sent; the page sends "diss_bias", so 3.0 V). DissModule's own settings
        (mode, current, Diss_from_ref, ...) are left as they are."""
        da = self.diss_action
        plt.close("all")

        da.Diss_tip_x = params.get("Diss_tip_x", -15)
        da.Diss_tip_y = params.get("Diss_tip_y", -15)
        da.Diss_bias = params.get("Diss_bias", 3.0)
        da.Diss_save_name = "diss_web_text"

        # With Diss_from_ref, DissModule places the tip relative to the reference
        # point; compute it now so the log shows where the tip really goes.
        da.set_diss_tip_position()
        send_to_ui({"type": "log", "data":
                    f"Dissociation at ({da.Diss_tip_x:.2f}, {da.Diss_tip_y:.2f}) nm: "
                    f"bias {da.Diss_bias} V, {da.Diss_mode}, current {da.Diss_current} nA, "
                    f"height {da.Diss_height} nm, sweep {da.Diss_sweep_mode}..."})

        da.perform_single_diss()
        self._send_current_fig(send_to_ui, panel="signal",
                               meta=f"({da.Diss_tip_x:.1f}, {da.Diss_tip_y:.1f}) nm, {da.Diss_bias} V")
        send_to_ui({"type": "log", "data": "Dissociation finished."})
