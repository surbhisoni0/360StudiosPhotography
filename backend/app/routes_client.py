"""Password-protected private client galleries."""
import os
import re
import tempfile
import time
import zipfile
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from .config import cfg
from .db import get_db
from .models import UnlockIn
from .security import (GALLERY_TTL, client_ip, hash_token, limiter, new_token, require_xhr, set_cookie,
                       verify_password)

router = APIRouter(prefix="/api/client")
SLUG_RE = re.compile(r"^[a-z0-9]{6,32}$")


def cookie_name(slug):
    return "cg_" + slug


def load_gallery(db, slug):
    if not SLUG_RE.match(slug):
        raise HTTPException(404, "This gallery isn't available.")
    g = db.execute("SELECT * FROM client_galleries WHERE slug=? AND active=1", (slug,)).fetchone()
    if not g:
        raise HTTPException(404, "This gallery isn't available.")
    if g["expires_at"] and date.today().isoformat() > g["expires_at"]:
        raise HTTPException(410, "This gallery link has expired. Please contact 360 Studios.")
    return g


def authed_gallery(slug: str, request: Request, db=Depends(get_db)):
    g = load_gallery(db, slug)
    tok = request.cookies.get(cookie_name(slug))
    ok = False
    if tok:
        s = db.execute("SELECT * FROM gallery_sessions WHERE token_hash=? AND gallery_id=?",
                       (hash_token(tok), g["id"])).fetchone()
        ok = bool(s and s["expires_at"] > time.time())
    if not ok:
        raise HTTPException(401, "Please enter the gallery password.")
    return g


@router.get("/{slug}/meta")
def meta(slug: str, request: Request, db=Depends(get_db)):
    limiter.check(f"gmeta:{client_ip(request)}", 60, 600, "requests")
    g = load_gallery(db, slug)
    return {"title": g["title"], "client_name": g["client_name"]}


@router.post("/{slug}/unlock")
def unlock(slug: str, data: UnlockIn, request: Request, response: Response, db=Depends(get_db),
           _=Depends(require_xhr)):
    limiter.check(f"unlock:{client_ip(request)}:{slug}", 8, 900, "password attempts")
    g = load_gallery(db, slug)
    if not verify_password(data.password, g["pw_hash"]):
        raise HTTPException(401, "That password isn't correct.")
    tok = new_token()
    db.execute("DELETE FROM gallery_sessions WHERE expires_at < ?", (time.time(),))
    db.execute("INSERT INTO gallery_sessions(token_hash,gallery_id,expires_at) VALUES(?,?,?)",
               (hash_token(tok), g["id"], time.time() + GALLERY_TTL))
    set_cookie(response, cookie_name(slug), tok, GALLERY_TTL, path=f"/api/client/{slug}")
    return {"ok": True}


@router.post("/{slug}/logout")
def logout(slug: str, request: Request, response: Response, db=Depends(get_db), _=Depends(require_xhr)):
    tok = request.cookies.get(cookie_name(slug))
    if tok:
        db.execute("DELETE FROM gallery_sessions WHERE token_hash=?", (hash_token(tok),))
    response.delete_cookie(cookie_name(slug), path=f"/api/client/{slug}")
    return {"ok": True}


@router.get("/{slug}/data")
def data(slug: str, g=Depends(authed_gallery), db=Depends(get_db)):
    favs = {r["image_id"] for r in db.execute("SELECT image_id FROM gallery_favourites WHERE gallery_id=?", (g["id"],))}
    base = f"/api/client/{slug}"
    imgs = []
    for i in db.execute("SELECT * FROM gallery_images WHERE gallery_id=? ORDER BY position,id", (g["id"],)):
        item = {"id": i["id"], "w": i["width"], "h": i["height"], "favourite": i["id"] in favs,
                "thumb": f"{base}/image/{i['id']}/thumb", "web": f"{base}/image/{i['id']}/web"}
        if g["allow_download"]:
            item["download"] = f"{base}/download/{i['id']}"
        imgs.append(item)
    return {"title": g["title"], "client_name": g["client_name"], "expires_at": g["expires_at"],
            "allow_download": bool(g["allow_download"]), "allow_favourites": bool(g["allow_favourites"]),
            "images": imgs, "favourite_count": len(favs)}


def _image_row(db, g, image_id):
    r = db.execute("SELECT * FROM gallery_images WHERE id=? AND gallery_id=?", (image_id, g["id"])).fetchone()
    if not r:
        raise HTTPException(404, "Photo not found.")
    return r


@router.get("/{slug}/image/{image_id}/{variant}")
def image(slug: str, image_id: int, variant: str, g=Depends(authed_gallery), db=Depends(get_db)):
    if variant not in ("thumb", "web"):
        raise HTTPException(404, "Not found.")
    r = _image_row(db, g, image_id)
    f = cfg.private_gallery_dir / str(g["id"]) / f"{Path(r['filename']).stem}_{variant}.jpg"
    if not f.is_file():
        raise HTTPException(404, "Photo not found.")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=600"})


@router.put("/{slug}/favourite/{image_id}")
def favourite(slug: str, image_id: int, body: dict, g=Depends(authed_gallery), db=Depends(get_db),
              _=Depends(require_xhr)):
    if not g["allow_favourites"]:
        raise HTTPException(403, "Favourites are switched off for this gallery.")
    _image_row(db, g, image_id)
    want = bool(body.get("favourite"))
    if want:
        db.execute("INSERT OR IGNORE INTO gallery_favourites(image_id,gallery_id) VALUES(?,?)", (image_id, g["id"]))
    else:
        db.execute("DELETE FROM gallery_favourites WHERE image_id=?", (image_id,))
    n = db.execute("SELECT COUNT(*) c FROM gallery_favourites WHERE gallery_id=?", (g["id"],)).fetchone()["c"]
    return {"ok": True, "favourite": want, "favourite_count": n}


def _safe_name(original, image_id):
    n = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(original or "").name)[:80]
    return n or f"photo-{image_id}.jpg"


@router.get("/{slug}/download/{image_id}")
def download(slug: str, image_id: int, g=Depends(authed_gallery), db=Depends(get_db)):
    if not g["allow_download"]:
        raise HTTPException(403, "Downloads are not enabled for this gallery.")
    r = _image_row(db, g, image_id)
    f = cfg.private_gallery_dir / str(g["id"]) / r["filename"]
    if not f.is_file():
        raise HTTPException(404, "Photo not found.")
    return FileResponse(f, filename=_safe_name(r["original_name"], image_id), headers={"Cache-Control": "private, no-store"})


@router.get("/{slug}/download-zip")
def download_zip(slug: str, favourites: int = 0, g=Depends(authed_gallery), db=Depends(get_db)):
    if not g["allow_download"]:
        raise HTTPException(403, "Downloads are not enabled for this gallery.")
    if favourites:
        q = ("SELECT i.* FROM gallery_images i JOIN gallery_favourites f ON f.image_id=i.id "
             "WHERE i.gallery_id=? ORDER BY i.position,i.id")
    else:
        q = "SELECT * FROM gallery_images WHERE gallery_id=? ORDER BY position,id"
    imgs = db.execute(q, (g["id"],)).fetchall()
    if not imgs:
        raise HTTPException(404, "There are no photos to download.")
    fd, tmp = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    used = set()
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for r in imgs:
            f = cfg.private_gallery_dir / str(g["id"]) / r["filename"]
            if f.is_file():
                name = _safe_name(r["original_name"], r["id"])
                while name in used:
                    name = f"{r['id']}-{name}"
                used.add(name)
                z.write(f, name)
    return FileResponse(tmp, media_type="application/zip", filename=("favourites.zip" if favourites else "gallery.zip"),
                        background=BackgroundTask(os.unlink, tmp), headers={"Cache-Control": "private, no-store"})
