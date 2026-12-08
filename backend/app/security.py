"""Password hashing, sessions, CSRF and rate limiting (stdlib only)."""
import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request

from .config import cfg
from .db import get_db

ADMIN_COOKIE = "studio_admin"
ADMIN_TTL = 8 * 3600
GALLERY_TTL = 12 * 3600


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    n, r, p = 2 ** 14, 8, 1
    dk = hashlib.scrypt(pw.encode(), salt=salt, n=n, r=r, p=p, dklen=32)
    return "scrypt$%d$%d$%d$%s$%s" % (n, r, p, base64.b64encode(salt).decode(), base64.b64encode(dk).decode())


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, dk = stored.split("$")
        calc = hashlib.scrypt(pw.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(calc, base64.b64decode(dk))
    except Exception:
        return False


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


class RateLimiter:
    def __init__(self):
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key: str, limit: int, window: int, what="requests"):
        now = time.time()
        with self.lock:
            q = self.hits[key]
            while q and q[0] < now - window:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(429, f"Too many {what}. Please wait a few minutes and try again.")
            q.append(now)

    def reset(self):
        with self.lock:
            self.hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    if cfg.trust_proxy:
        xff = request.headers.get("x-forwarded-for")
        if xff:
            return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def require_admin(request: Request, db=Depends(get_db)):
    """Authentication + CSRF for every admin endpoint."""
    tok = request.cookies.get(ADMIN_COOKIE)
    if not tok:
        raise HTTPException(401, "Please sign in.")
    row = db.execute("SELECT s.*, a.username FROM admin_sessions s JOIN admins a ON a.id=s.admin_id WHERE token_hash=?",
                     (hash_token(tok),)).fetchone()
    if not row or row["expires_at"] < time.time():
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        sent = request.headers.get("x-csrf-token", "")
        if not sent or not hmac.compare_digest(sent, row["csrf"]):
            raise HTTPException(403, "Security token missing or invalid. Reload the page and try again.")
    return {"id": row["admin_id"], "username": row["username"], "csrf": row["csrf"]}


def set_cookie(response, name, value, max_age, path="/", samesite="lax"):
    response.set_cookie(name, value, max_age=max_age, httponly=True, secure=cfg.cookie_secure,
                        samesite=samesite, path=path)


def require_xhr(request: Request):
    """Cross-site forms cannot set custom headers, so this blocks CSRF on cookie-authenticated client-gallery calls."""
    if request.headers.get("x-requested-with") != "studio":
        raise HTTPException(403, "Invalid request.")
