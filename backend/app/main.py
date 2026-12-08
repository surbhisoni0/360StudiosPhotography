"""360 Studios - FastAPI app. Serves the static frontend AND the JSON API from one origin (recommended setup)."""
import logging
import os
import re
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from . import routes_admin, routes_assistant, routes_client, routes_public
from .config import cfg
from .db import connect, init_db
from .security import hash_password
from .seed import seed_if_empty, migrate_supplied_photo_collections

log = logging.getLogger("studio")
PAGES = ["index", "portfolio", "journal", "about", "contact", "plan", "privacy"]
HTML_NAME = re.compile(r"^[a-z0-9-]+\.html$")


def bootstrap():
    cfg.public_upload_dir.mkdir(parents=True, exist_ok=True)
    (cfg.public_upload_dir / "thumb").mkdir(parents=True, exist_ok=True)
    cfg.private_gallery_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    db = connect()
    try:
        seed_if_empty(db)
        migrate_supplied_photo_collections(db)
        if cfg.admin_username and cfg.admin_password:
            if len(cfg.admin_password) < 12:
                log.warning("ADMIN_PASSWORD is shorter than 12 characters - admin account NOT created.")
            else:
                db.execute("INSERT INTO admins(username,pw_hash) VALUES(?,?) ON CONFLICT(username) DO UPDATE SET pw_hash=excluded.pw_hash",
                           (cfg.admin_username, hash_password(cfg.admin_password)))
        elif not db.execute("SELECT 1 FROM admins").fetchone():
            log.warning("No admin account exists. Set ADMIN_USERNAME and ADMIN_PASSWORD (12+ chars) to enable /admin.")
        db.commit()
    finally:
        db.close()


_booted = False


def bootstrap_once():
    global _booted
    if not _booted:
        bootstrap()
        _booted = True


@asynccontextmanager
async def lifespan(app):
    bootstrap_once()
    yield


if os.environ.get("VERCEL"):
    bootstrap_once()  # Vercel may not run the lifespan startup, so set up the database at import


app = FastAPI(title="360 Studios", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

if cfg.cors_origins:
    app.add_middleware(CORSMiddleware, allow_origins=cfg.cors_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Content-Type", "X-CSRF-Token", "X-Requested-With"])


def csp():
    scripts, connect_src = ["'self'"], ["'self'"]
    if cfg.ga4:
        scripts.append("https://www.googletagmanager.com")
        connect_src += ["https://www.google-analytics.com", "https://*.google-analytics.com",
                        "https://*.analytics.google.com", "https://www.googletagmanager.com"]
    if cfg.plausible_domain:
        u = urlparse(cfg.plausible_src)
        origin = f"{u.scheme}://{u.netloc}"
        scripts.append(origin)
        connect_src.append(origin)
    return "; ".join([
        "default-src 'self'", "script-src " + " ".join(scripts), "connect-src " + " ".join(connect_src),
        "img-src 'self' data: blob: https:", "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src https://fonts.gstatic.com", "media-src 'self' https:", "object-src 'none'", "base-uri 'self'",
        "form-action 'self'", "frame-ancestors 'none'"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    resp.headers.setdefault("Content-Security-Policy", csp())
    if cfg.cookie_secure:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    p = request.url.path
    if p.startswith("/api/admin"):
        resp.headers["Cache-Control"] = "no-store"
    elif p.startswith("/api/client"):
        resp.headers.setdefault("Cache-Control", "no-store")  # image route sets its own "private" caching
    elif p.startswith("/api/"):
        resp.headers.setdefault("Cache-Control", "no-cache")
    return resp


# Uniform error shape the frontend understands: {"ok": false, "detail": [{"msg": "..."}]}
@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc):
    detail = []
    for e in exc.errors():
        msg = re.sub(r"^Value error, ", "", e.get("msg", "Please check your details."))
        loc = [str(x) for x in e.get("loc", []) if x not in ("body", "query")]
        if e.get("type") == "missing":
            msg = "Please fill in the required fields."
        detail.append({"msg": msg, "field": loc[-1] if loc else ""})
    return JSONResponse({"ok": False, "detail": detail}, status_code=422)


@app.exception_handler(HTTPException)
async def http_handler(request, exc):
    return JSONResponse({"ok": False, "detail": [{"msg": str(exc.detail)}]}, status_code=exc.status_code,
                        headers=getattr(exc, "headers", None))


app.include_router(routes_public.router)
app.include_router(routes_client.router)
app.include_router(routes_admin.router)
app.include_router(routes_assistant.router)


@app.get("/robots.txt")
def robots():
    return PlainTextResponse(f"User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /api/\nDisallow: /gallery.html\n\n"
                             f"Sitemap: {cfg.site_url}/sitemap.xml\n")


@app.get("/sitemap.xml")
def sitemap():
    urls = "".join(f"<url><loc>{cfg.site_url}/{'' if p == 'index' else p + '.html'}</loc></url>" for p in PAGES)
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                    media_type="application/xml")


def render_page(name: str, extra_headers=None):
    f = cfg.frontend_dir / name
    if not HTML_NAME.match(name) or not f.is_file():
        raise HTTPException(404, "Page not found.")
    html = f.read_text(encoding="utf-8").replace("%SITE_URL%", cfg.site_url)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache", **(extra_headers or {})})


@app.get("/_debug")
def debug():
    """Temporary diagnostics - remove once the site loads."""
    import os
    from pathlib import Path

    def ls(p):
        try:
            return sorted(os.listdir(p))[:40]
        except Exception as ex:
            return f"error: {ex}"
    base = Path(__file__).resolve().parent.parent
    return {"file": str(Path(__file__).resolve()), "cwd": os.getcwd(),
            "frontend_dir": str(cfg.frontend_dir), "frontend_has_index": (cfg.frontend_dir / "index.html").is_file(),
            "ls_backend": ls(base), "ls_backend_parent": ls(base.parent), "ls_cwd": ls(os.getcwd()),
            "ls_var_task": ls("/var/task"), "data_dir": str(cfg.data_dir), "ls_data": ls(cfg.data_dir)}


@app.get("/")
def home():
    return render_page("index.html")


@app.get("/admin")
@app.get("/admin/")
def admin_page():
    return render_page("admin.html", {"X-Robots-Tag": "noindex, nofollow"})


@app.get("/{name}.html")
def page(name: str):
    h = {"X-Robots-Tag": "noindex, nofollow"} if name in ("gallery", "admin") else None
    return render_page(name + ".html", h)


for sub in ("css", "js", "images"):
    d = cfg.frontend_dir / sub
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass  # read-only host (e.g. Vercel): folder must already exist
    if d.is_dir():
        app.mount("/" + sub, StaticFiles(directory=str(d)), name=sub)
    else:
        log.warning("Frontend folder missing: %s", d)
try:
    cfg.public_upload_dir.mkdir(parents=True, exist_ok=True)
except OSError:
    pass
if cfg.public_upload_dir.is_dir():
    app.mount("/media/portfolio", StaticFiles(directory=str(cfg.public_upload_dir)), name="media")
