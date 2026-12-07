"""Shortcut so the old start command keeps working; the app itself is in AutoOSS_web/.

    python -m uvicorn autooss_web_main:autooss_main --host 0.0.0.0 --port 8000 --reload
"""
from AutoOSS_web.autooss_web_main import autooss_main  # noqa: F401
