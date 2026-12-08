"""Vercel entry point: exposes the FastAPI app from backend/app/main.py.
If the app fails to start, the error is shown on the page so it can be fixed (remove this safety net later)."""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

try:
    from app.main import app
except Exception:
    _err = traceback.format_exc()
    listing = ""
    try:
        listing = "\n".join(sorted(os.listdir(ROOT)))
    except Exception:
        pass

    async def app(scope, receive, send):  # minimal ASGI app that prints the startup error
        if scope["type"] != "http":
            return
        body = ("STARTUP ERROR\n\n" + _err + "\n\nProject root: " + ROOT + "\n" + listing).encode()
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8")]})
        await send({"type": "http.response.body", "body": body})
