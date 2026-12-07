"""Start the AutoOSS web server and open the Dashboard in the browser.

    python run_autooss.py                  # settings from config.json
    python run_autooss.py --port 8080
    python run_autooss.py --host 0.0.0.0   # let other PCs on the network open the page
"""
import argparse
import os
import sys
import threading
import webbrowser
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
os.chdir(APP_DIR)                     # relative paths in the code start here
sys.path.insert(0, str(APP_DIR))

from AutoOSS_web import app_config  # noqa: E402


def main():
    server = app_config.load()["server"]
    parser = argparse.ArgumentParser(description="AutoOSS web control for Nanonis")
    parser.add_argument("--host", default=server["host"])
    parser.add_argument("--port", type=int, default=server["port"])
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = parser.parse_args()

    import uvicorn

    url = f"http://{'localhost' if args.host in ('0.0.0.0', '127.0.0.1') else args.host}:{args.port}/"
    print(f"AutoOSS: starting at {url}  (Ctrl+C to stop)")
    if args.host == "0.0.0.0":
        print("AutoOSS: the page is reachable from other PCs on this network.")
    if server.get("open_browser", True) and not args.no_browser:
        threading.Timer(2.0, webbrowser.open, args=(url,)).start()

    uvicorn.run("AutoOSS_web.autooss_web_main:autooss_main", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
