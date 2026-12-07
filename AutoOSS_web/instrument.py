"""The connection to one Nanonis controller, opened and closed from the web page.

The server starts without an instrument. Connecting creates the Nanonis
controller and the scan / move / dissociate modules, and hands them to every
runner; disconnecting takes them away again.
"""
import threading
import time

from AutoOSS.nanonisTCP.nanonisController import nanonisController
from AutoOSS.action_modules.scan_module import ScanModule
from AutoOSS.action_modules.diss_module import DissModule
from AutoOSS.action_modules.move_module import MoveModule

# Attributes a runner may have; each is set on connect and cleared on disconnect.
RUNNER_ATTRS = ("nano_control", "scan_action", "diss_action", "move_action")


class NotConnectedError(RuntimeError):
    pass


class Instrument:

    def __init__(self, runners):
        self.runners = runners
        self._lock = threading.Lock()
        self.nano_control = None
        self.scan_action = None
        self.diss_action = None
        self.move_action = None
        self.ip = None
        self.port = None
        self.version = None
        self.connected_at = None
        self.last_error = None

    @property
    def connected(self):
        return self.nano_control is not None

    def status(self):
        return {
            "connected": self.connected,
            "ip": self.ip,
            "port": self.port,
            "version": self.version,
            "connected_at": self.connected_at,
            "last_error": self.last_error,
            "busy": [r.name for r in self.runners if r.is_running],
        }

    def connect(self, ip, port, version, timeout=5.0):
        """Open the TCP connection and create the modules. Raises on failure."""
        with self._lock:
            if self.connected:
                self._close()
            self.last_error = None
            nc = None
            try:
                nc = nanonisController(IP=ip, PORT=int(port), version=int(version),
                                       connect_timeout=timeout)
                # The modules query the instrument while they are created; a time
                # limit stops a wrong address (something else listening) from hanging.
                nc.nanonisTCP.s.settimeout(max(timeout, 10))
                scan_action = ScanModule(nc)
                diss_action = DissModule(nc)
                move_action = MoveModule(nc)
                nc.nanonisTCP.s.settimeout(None)
            except Exception as e:
                if nc is not None:
                    try:
                        nc.nanonisTCP.close_connection()
                    except OSError:
                        pass
                self.last_error = f"{type(e).__name__}: {e}"
                raise

            self.nano_control = nc
            self.scan_action = scan_action
            self.diss_action = diss_action
            self.move_action = move_action
            self.ip, self.port, self.version = ip, int(port), int(version)
            self.connected_at = time.strftime("%Y-%m-%d %H:%M:%S")
            self._attach()

    def disconnect(self):
        with self._lock:
            busy = [r.name for r in self.runners if r.is_running]
            if busy:
                raise RuntimeError(f"Stop the running routine first: {', '.join(busy)}.")
            self._close()

    def _close(self):
        if self.nano_control is not None:
            try:
                self.nano_control.nanonisTCP.close_connection()
            except OSError:
                pass
        self.nano_control = self.scan_action = self.diss_action = self.move_action = None
        self.connected_at = None
        self._attach()

    def _attach(self):
        for runner in self.runners:
            for attr in RUNNER_ATTRS:
                if hasattr(runner, attr):
                    setattr(runner, attr, getattr(self, attr))
