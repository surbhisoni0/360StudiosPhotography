"""Vercel entry point: exposes the FastAPI app from backend/app/main.py.
vercel.json sends every request here with the real page address in ?__p=..., restored below.
If the app fails to start, the error is shown on the page (remove this safety net later)."""
import json
import os
import sys
import traceback
from urllib.parse import parse_qsl, unquote, urlencode

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

try:
    from app.main import app as _fastapi_app
except Exception:
    _err = traceback.format_exc()
    listing = ""
    try:
        listing = "\n".join(sorted(os.listdir(ROOT)))
    except Exception:
        pass

    async def _fastapi_app(scope, receive, send):  # minimal ASGI app that prints the startup error
        if scope["type"] != "http":
            return
        body = ("STARTUP ERROR\n\n" + _err + "\n\nProject root: " + ROOT + "\n" + listing).encode()
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8")]})
        await send({"type": "http.response.body", "body": body})


async def app(scope, receive, send):
    """Restore the original URL path that vercel.json put in the __p query value."""
    if scope["type"] == "http":
        pairs = parse_qsl(scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True)
        orig = None
        rest = []
        for k, v in pairs:
            if k == "__p" and orig is None:
                orig = v
            else:
                rest.append((k, v))
        if orig is not None:
            path = "/" + unquote(orig).lstrip("/")
            scope = dict(scope)
            scope["path"] = path
            scope["raw_path"] = path.encode("utf-8")
            scope["query_string"] = urlencode(rest).encode("latin-1")
        # Fallback: if Vercel hands us its own function path, treat it as the home page
        if scope.get("path", "").rstrip("/") in ("/api/index", "/api/index.py"):
            scope = dict(scope)
            scope["path"] = "/"
            scope["raw_path"] = b"/"
        if scope["path"].rstrip("/") == "/_debug":  # temporary diagnostics page
            info = {
                "path_seen_by_app": scope["path"],
                "original_query_string": (scope.get("query_string") or b"").decode("latin-1"),
                "header_names": sorted(k.decode("latin-1") for k, _ in scope.get("headers", [])),
                "root_files": sorted(os.listdir(ROOT)),
                "frontend_exists": os.path.isdir(os.path.join(ROOT, "frontend-static")),
                "frontend_files": sorted(os.listdir(os.path.join(ROOT, "frontend-static")))[:30]
                if os.path.isdir(os.path.join(ROOT, "frontend-static")) else [],
                "app_import_ok": not isinstance(globals().get("_err"), str),
            }
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": json.dumps(info, indent=2).encode()})
            return
    await _fastapi_app(scope, receive, send)
