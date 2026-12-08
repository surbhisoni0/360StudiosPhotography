"""Admin API. Every route except /login requires a valid session cookie; state-changing calls also need the CSRF header."""
import json
import re
import secrets
import shutil
import time
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field, field_validator

from .config import cfg
from .db import get_db, get_setting, rows, set_setting
from .images import read_upload, save_gallery_image, save_public_image
from .models import LoginIn
from .security import (ADMIN_COOKIE, ADMIN_TTL, client_ip, hash_password, hash_token, limiter, new_token,
                       require_admin, set_cookie, verify_password)

router = APIRouter(prefix="/api/admin")
protected = APIRouter(dependencies=[Depends(require_admin)])

ENQUIRY_STATUSES = ["new", "contacted", "quoted", "booked", "closed"]
NEWSLETTER_STATUSES = ["subscribed", "unsubscribed"]
BOOKING_STATUSES = ["pending", "confirmed", "completed", "declined", "cancelled"]
PLACEMENTS = ["vision", "pfolio", "albums"]
_DUMMY_HASH = hash_password("not-a-real-password")


def slugify(text, fallback="item"):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower().replace("&", "and")).strip("-")
    return s[:60] or fallback


def unique_slug(db, table, base):
    slug, n = base, 2
    while db.execute(f"SELECT 1 FROM {table} WHERE slug=?", (slug,)).fetchone():
        slug, n = f"{base}-{n}", n + 1
    return slug


def txt(v, n):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", (v or "")).strip()[:n]


# ================= auth =================
@router.post("/login")
def login(data: LoginIn, request: Request, response: Response, db=Depends(get_db)):
    limiter.check(f"login:{client_ip(request)}", 6, 900, "sign-in attempts")
    row = db.execute("SELECT * FROM admins WHERE username=?", (data.username.strip(),)).fetchone()
    ok = verify_password(data.password, row["pw_hash"] if row else _DUMMY_HASH)
    if not row or not ok:
        raise HTTPException(401, "Incorrect username or password.")
    tok, csrf = new_token(), new_token()
    db.execute("DELETE FROM admin_sessions WHERE expires_at < ?", (time.time(),))
    db.execute("INSERT INTO admin_sessions(token_hash,admin_id,csrf,expires_at) VALUES(?,?,?,?)",
               (hash_token(tok), row["id"], csrf, time.time() + ADMIN_TTL))
    set_cookie(response, ADMIN_COOKIE, tok, ADMIN_TTL, samesite="strict")
    return {"ok": True, "username": row["username"], "csrf": csrf}


@router.post("/logout")
def logout(request: Request, response: Response, db=Depends(get_db)):
    tok = request.cookies.get(ADMIN_COOKIE)
    if tok:
        db.execute("DELETE FROM admin_sessions WHERE token_hash=?", (hash_token(tok),))
    response.delete_cookie(ADMIN_COOKIE, path="/")
    return {"ok": True}


@protected.get("/me")
def me(a=Depends(require_admin)):
    return {"username": a["username"], "csrf": a["csrf"]}


@protected.get("/dashboard")
def dashboard(db=Depends(get_db)):
    c = lambda q: db.execute(q).fetchone()[0]
    return {
        "new_enquiries": c("SELECT COUNT(*) FROM enquiries WHERE kind='contact' AND status='new'"),
        "pending_bookings": c("SELECT COUNT(*) FROM bookings WHERE status='pending'"),
        "subscribers": c("SELECT COUNT(*) FROM enquiries WHERE kind='newsletter' AND status='subscribed'"),
        "projects": c("SELECT COUNT(*) FROM projects"), "galleries": c("SELECT COUNT(*) FROM client_galleries"),
        "packages": c("SELECT COUNT(*) FROM packages WHERE active=1"),
        "ai_enabled": cfg.ai_enabled, "analytics": bool(cfg.ga4 or cfg.plausible_domain),
        "recent_bookings": rows(db.execute("SELECT ref,name,event_type,event_date,status,created_at FROM bookings ORDER BY id DESC LIMIT 5")),
        "recent_enquiries": rows(db.execute("SELECT id,name,email,status,created_at FROM enquiries WHERE kind='contact' ORDER BY id DESC LIMIT 5")),
    }


# ================= projects =================
class ProjectIn(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    couple: str = ""
    category: str = Field(default="Wedding", max_length=40)
    year: Optional[int] = Field(default=None, ge=1990, le=2100)
    date_text: str = ""
    location: str = ""
    description: str = ""
    featured: bool = False
    published: bool = True
    placement: list[str] = []
    album_count: Optional[int] = Field(default=None, ge=0, le=100000)
    sort_order: int = 0

    @field_validator("placement")
    @classmethod
    def v_pl(cls, v):
        return [p for p in v if p in PLACEMENTS]


def project_admin(db, p):
    d = dict(p)
    d["placement"] = [x for x in p["placement"].split(",") if x]
    d["images"] = rows(db.execute("SELECT id,url,alt,position FROM project_images WHERE project_id=? ORDER BY position,id", (p["id"],)))
    return d


def project_values(b: ProjectIn):
    return (txt(b.title, 140), txt(b.couple, 140), txt(b.category, 40) or "Wedding", b.year, txt(b.date_text, 40),
            txt(b.location, 140), txt(b.description, 4000), int(b.featured), int(b.published),
            ",".join(b.placement), b.album_count, b.sort_order)


@protected.get("/projects")
def projects_list(db=Depends(get_db)):
    return [project_admin(db, p) for p in db.execute("SELECT * FROM projects ORDER BY sort_order,id")]


@protected.post("/projects")
def projects_create(b: ProjectIn, db=Depends(get_db)):
    slug = unique_slug(db, "projects", slugify(b.title, "project"))
    cur = db.execute("INSERT INTO projects(slug,title,couple,category,year,date_text,location,description,featured,"
                     "published,placement,album_count,sort_order) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (slug,) + project_values(b))
    return project_admin(db, db.execute("SELECT * FROM projects WHERE id=?", (cur.lastrowid,)).fetchone())


def _project(db, pid):
    p = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        raise HTTPException(404, "Project not found.")
    return p


@protected.put("/projects/{pid}")
def projects_update(pid: int, b: ProjectIn, db=Depends(get_db)):
    _project(db, pid)
    db.execute("UPDATE projects SET title=?,couple=?,category=?,year=?,date_text=?,location=?,description=?,featured=?,"
               "published=?,placement=?,album_count=?,sort_order=? WHERE id=?", project_values(b) + (pid,))
    return project_admin(db, _project(db, pid))


def _remove_public_file(filename):
    if filename:
        for f in (cfg.public_upload_dir / filename, cfg.public_upload_dir / "thumb" / filename):
            f.unlink(missing_ok=True)


@protected.delete("/projects/{pid}")
def projects_delete(pid: int, db=Depends(get_db)):
    _project(db, pid)
    for i in db.execute("SELECT filename FROM project_images WHERE project_id=?", (pid,)).fetchall():
        _remove_public_file(i["filename"])
    db.execute("DELETE FROM projects WHERE id=?", (pid,))
    return {"ok": True}


@protected.post("/projects/{pid}/images")
def project_images_upload(pid: int, files: list[UploadFile] = File(...), db=Depends(get_db)):
    p = _project(db, pid)
    pos = db.execute("SELECT COALESCE(MAX(position),-1)+1 FROM project_images WHERE project_id=?", (pid,)).fetchone()[0]
    if len(files) > 40:
        raise HTTPException(400, "Please upload at most 40 images at a time.")
    for f in files:
        name = save_public_image(read_upload(f), f.filename or "image")
        alt = txt(p["couple"] or p["title"], 100) + " wedding" + (f", {p['location']}" if p["location"] else "")
        db.execute("INSERT INTO project_images(project_id,url,filename,alt,position) VALUES(?,?,?,?,?)",
                   (pid, f"/media/portfolio/{name}", name, alt, pos))
        pos += 1
    return project_admin(db, _project(db, pid))


class ImageUrlIn(BaseModel):
    url: str = Field(max_length=800)
    alt: str = Field(default="", max_length=200)


@protected.post("/projects/{pid}/images/url")
def project_images_url(pid: int, b: ImageUrlIn, db=Depends(get_db)):
    _project(db, pid)
    if not re.match(r"^https://[^\s\"'<>]+$", b.url):
        raise HTTPException(422, "Image links must start with https://")
    pos = db.execute("SELECT COALESCE(MAX(position),-1)+1 FROM project_images WHERE project_id=?", (pid,)).fetchone()[0]
    db.execute("INSERT INTO project_images(project_id,url,alt,position) VALUES(?,?,?,?)", (pid, b.url, txt(b.alt, 200), pos))
    return project_admin(db, _project(db, pid))


class ImagePatch(BaseModel):
    alt: Optional[str] = Field(default=None, max_length=200)
    position: Optional[int] = None


@protected.patch("/projects/{pid}/images/{iid}")
def project_image_patch(pid: int, iid: int, b: ImagePatch, db=Depends(get_db)):
    if not db.execute("SELECT 1 FROM project_images WHERE id=? AND project_id=?", (iid, pid)).fetchone():
        raise HTTPException(404, "Image not found.")
    if b.alt is not None:
        db.execute("UPDATE project_images SET alt=? WHERE id=?", (txt(b.alt, 200), iid))
    if b.position is not None:
        db.execute("UPDATE project_images SET position=? WHERE id=?", (b.position, iid))
    return project_admin(db, _project(db, pid))


class OrderIn(BaseModel):
    ids: list[int]


@protected.put("/projects/{pid}/images-order")
def project_images_order(pid: int, b: OrderIn, db=Depends(get_db)):
    for pos, iid in enumerate(b.ids):
        db.execute("UPDATE project_images SET position=? WHERE id=? AND project_id=?", (pos, iid, pid))
    return project_admin(db, _project(db, pid))


@protected.delete("/projects/{pid}/images/{iid}")
def project_image_delete(pid: int, iid: int, db=Depends(get_db)):
    r = db.execute("SELECT filename FROM project_images WHERE id=? AND project_id=?", (iid, pid)).fetchone()
    if not r:
        raise HTTPException(404, "Image not found.")
    _remove_public_file(r["filename"])
    db.execute("DELETE FROM project_images WHERE id=?", (iid,))
    return project_admin(db, _project(db, pid))


@protected.post("/media")
def media_upload(file: UploadFile = File(...)):
    return {"url": "/media/portfolio/" + save_public_image(read_upload(file), file.filename or "image")}


# ================= journal =================
class JournalIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(default="", max_length=60)
    date_text: str = Field(default="", max_length=40)
    read_text: str = Field(default="", max_length=30)
    excerpt: str = Field(default="", max_length=600)
    image: str = Field(default="", max_length=800)
    featured: bool = False
    published: bool = True

    @field_validator("image")
    @classmethod
    def v_img(cls, v):
        if v and not re.match(r"^(https://[^\s\"'<>]+|/media/portfolio/[A-Za-z0-9._-]+)$", v):
            raise ValueError("Image must be an https:// link or an uploaded image.")
        return v


@protected.get("/journal")
def journal_list(db=Depends(get_db)):
    return rows(db.execute("SELECT * FROM journal ORDER BY sort_order,id"))


def _journal_vals(b):
    return (txt(b.title, 160), txt(b.category, 60), txt(b.date_text, 40), txt(b.read_text, 30), txt(b.excerpt, 600),
            b.image, int(b.featured), int(b.published))


@protected.post("/journal")
def journal_create(b: JournalIn, db=Depends(get_db)):
    slug = unique_slug(db, "journal", slugify(b.title, "post"))
    n = db.execute("SELECT COALESCE(MAX(sort_order),-1)+1 FROM journal").fetchone()[0]
    if b.featured:
        db.execute("UPDATE journal SET featured=0")
    cur = db.execute("INSERT INTO journal(slug,title,category,date_text,read_text,excerpt,image,featured,published,sort_order)"
                     " VALUES(?,?,?,?,?,?,?,?,?,?)", (slug,) + _journal_vals(b) + (n,))
    return dict(db.execute("SELECT * FROM journal WHERE id=?", (cur.lastrowid,)).fetchone())


@protected.put("/journal/{jid}")
def journal_update(jid: int, b: JournalIn, db=Depends(get_db)):
    if not db.execute("SELECT 1 FROM journal WHERE id=?", (jid,)).fetchone():
        raise HTTPException(404, "Post not found.")
    if b.featured:
        db.execute("UPDATE journal SET featured=0")
    db.execute("UPDATE journal SET title=?,category=?,date_text=?,read_text=?,excerpt=?,image=?,featured=?,published=? WHERE id=?",
               _journal_vals(b) + (jid,))
    return dict(db.execute("SELECT * FROM journal WHERE id=?", (jid,)).fetchone())


@protected.delete("/journal/{jid}")
def journal_delete(jid: int, db=Depends(get_db)):
    db.execute("DELETE FROM journal WHERE id=?", (jid,))
    return {"ok": True}


# ================= enquiries & bookings =================
class StatusIn(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


def _list(db, table, request: Request):
    q = request.query_params
    where, args = ["1=1"], []
    if q.get("status"):
        where.append("status=?"); args.append(q["status"])
    if q.get("kind") and table == "enquiries":
        where.append("kind=?"); args.append(q["kind"])
    if q.get("q"):
        like = f"%{q['q'][:80]}%"
        where.append("(name LIKE ? OR email LIKE ? OR message LIKE ?)"); args += [like, like, like]
    return rows(db.execute(f"SELECT * FROM {table} WHERE {' AND '.join(where)} ORDER BY id DESC LIMIT 500", args))


@protected.get("/enquiries")
def enquiries_list(request: Request, db=Depends(get_db)):
    return {"items": _list(db, "enquiries", request), "statuses": ENQUIRY_STATUSES, "newsletter_statuses": NEWSLETTER_STATUSES}


@protected.patch("/enquiries/{eid}")
def enquiry_patch(eid: int, b: StatusIn, db=Depends(get_db)):
    r = db.execute("SELECT * FROM enquiries WHERE id=?", (eid,)).fetchone()
    if not r:
        raise HTTPException(404, "Enquiry not found.")
    allowed = NEWSLETTER_STATUSES if r["kind"] == "newsletter" else ENQUIRY_STATUSES
    if b.status is not None:
        if b.status not in allowed:
            raise HTTPException(422, "Invalid status.")
        db.execute("UPDATE enquiries SET status=? WHERE id=?", (b.status, eid))
    if b.notes is not None:
        db.execute("UPDATE enquiries SET notes=? WHERE id=?", (txt(b.notes, 2000), eid))
    return dict(db.execute("SELECT * FROM enquiries WHERE id=?", (eid,)).fetchone())


@protected.delete("/enquiries/{eid}")
def enquiry_delete(eid: int, db=Depends(get_db)):
    db.execute("DELETE FROM enquiries WHERE id=?", (eid,))
    return {"ok": True}


@protected.get("/bookings")
def bookings_list(request: Request, db=Depends(get_db)):
    return {"items": _list(db, "bookings", request), "statuses": BOOKING_STATUSES}


@protected.patch("/bookings/{bid}")
def booking_patch(bid: int, b: StatusIn, db=Depends(get_db)):
    if not db.execute("SELECT 1 FROM bookings WHERE id=?", (bid,)).fetchone():
        raise HTTPException(404, "Booking not found.")
    if b.status is not None:
        if b.status not in BOOKING_STATUSES:
            raise HTTPException(422, "Invalid status.")
        db.execute("UPDATE bookings SET status=? WHERE id=?", (b.status, bid))
    if b.notes is not None:
        db.execute("UPDATE bookings SET notes=? WHERE id=?", (txt(b.notes, 2000), bid))
    return dict(db.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone())


@protected.delete("/bookings/{bid}")
def booking_delete(bid: int, db=Depends(get_db)):
    db.execute("DELETE FROM bookings WHERE id=?", (bid,))
    return {"ok": True}


# ================= packages & add-ons =================
class PackageIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    tagline: str = Field(default="", max_length=200)
    price_amount: Optional[int] = Field(default=None, ge=0, le=100_000_000)
    price_unit: str = "flat"
    currency: str = Field(default="INR", max_length=5)
    features: list[str] = []
    highlight: bool = False
    active: bool = True
    sort_order: int = 0

    @field_validator("price_unit")
    @classmethod
    def v_unit(cls, v):
        if v not in ("flat", "per_day"):
            raise ValueError("Price unit must be 'flat' or 'per_day'.")
        return v


def _pk(r):
    d = dict(r)
    d["features"] = json.loads(d["features"] or "[]")
    return d


def _pk_vals(b):
    feats = [txt(f, 160) for f in b.features if txt(f, 160)][:20]
    return (txt(b.name, 80), txt(b.tagline, 200), b.price_amount, b.price_unit, txt(b.currency, 5).upper() or "INR",
            json.dumps(feats), int(b.highlight), int(b.active), b.sort_order)


@protected.get("/packages")
def packages_list(db=Depends(get_db)):
    return {"packages": [_pk(r) for r in db.execute("SELECT * FROM packages ORDER BY sort_order,id")],
            "addons": rows(db.execute("SELECT * FROM addons ORDER BY id"))}


@protected.post("/packages")
def packages_create(b: PackageIn, db=Depends(get_db)):
    cur = db.execute("INSERT INTO packages(name,tagline,price_amount,price_unit,currency,features,highlight,active,sort_order)"
                     " VALUES(?,?,?,?,?,?,?,?,?)", _pk_vals(b))
    return _pk(db.execute("SELECT * FROM packages WHERE id=?", (cur.lastrowid,)).fetchone())


@protected.put("/packages/{pid}")
def packages_update(pid: int, b: PackageIn, db=Depends(get_db)):
    if not db.execute("SELECT 1 FROM packages WHERE id=?", (pid,)).fetchone():
        raise HTTPException(404, "Package not found.")
    db.execute("UPDATE packages SET name=?,tagline=?,price_amount=?,price_unit=?,currency=?,features=?,highlight=?,active=?,sort_order=? WHERE id=?",
               _pk_vals(b) + (pid,))
    return _pk(db.execute("SELECT * FROM packages WHERE id=?", (pid,)).fetchone())


@protected.delete("/packages/{pid}")
def packages_delete(pid: int, db=Depends(get_db)):
    db.execute("DELETE FROM packages WHERE id=?", (pid,))
    return {"ok": True}


class AddonIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price_amount: int = Field(ge=0, le=100_000_000)
    active: bool = True


@protected.post("/addons")
def addons_create(b: AddonIn, db=Depends(get_db)):
    cur = db.execute("INSERT INTO addons(name,price_amount,active) VALUES(?,?,?)", (txt(b.name, 80), b.price_amount, int(b.active)))
    return dict(db.execute("SELECT * FROM addons WHERE id=?", (cur.lastrowid,)).fetchone())


@protected.put("/addons/{aid}")
def addons_update(aid: int, b: AddonIn, db=Depends(get_db)):
    db.execute("UPDATE addons SET name=?,price_amount=?,active=? WHERE id=?", (txt(b.name, 80), b.price_amount, int(b.active), aid))
    r = db.execute("SELECT * FROM addons WHERE id=?", (aid,)).fetchone()
    if not r:
        raise HTTPException(404, "Add-on not found.")
    return dict(r)


@protected.delete("/addons/{aid}")
def addons_delete(aid: int, db=Depends(get_db)):
    db.execute("DELETE FROM addons WHERE id=?", (aid,))
    return {"ok": True}


# ================= client galleries =================
class GalleryIn(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    client_name: str = Field(default="", max_length=140)
    password: str = Field(default="", max_length=200)
    expires_at: str = ""
    allow_download: bool = False
    allow_favourites: bool = True
    active: bool = True

    @field_validator("expires_at")
    @classmethod
    def v_exp(cls, v):
        v = v.strip()
        if v:
            try:
                date.fromisoformat(v)
            except ValueError:
                raise ValueError("Expiry must be a valid date.")
        return v


def gallery_admin(db, g, images=False):
    d = {k: g[k] for k in ("id", "slug", "title", "client_name", "expires_at", "allow_download", "allow_favourites", "active", "created_at")}
    for k in ("allow_download", "allow_favourites", "active"):
        d[k] = bool(d[k])
    d["share_url"] = f"{cfg.site_url}/gallery.html?g={g['slug']}"
    d["image_count"] = db.execute("SELECT COUNT(*) FROM gallery_images WHERE gallery_id=?", (g["id"],)).fetchone()[0]
    d["favourite_count"] = db.execute("SELECT COUNT(*) FROM gallery_favourites WHERE gallery_id=?", (g["id"],)).fetchone()[0]
    if images:
        d["images"] = rows(db.execute(
            "SELECT i.id,i.original_name,i.width,i.height,(f.image_id IS NOT NULL) AS favourite FROM gallery_images i "
            "LEFT JOIN gallery_favourites f ON f.image_id=i.id WHERE i.gallery_id=? ORDER BY i.position,i.id", (g["id"],)))
    return d


def _gallery(db, gid):
    g = db.execute("SELECT * FROM client_galleries WHERE id=?", (gid,)).fetchone()
    if not g:
        raise HTTPException(404, "Gallery not found.")
    return g


@protected.get("/galleries")
def galleries_list(db=Depends(get_db)):
    return [gallery_admin(db, g) for g in db.execute("SELECT * FROM client_galleries ORDER BY id DESC")]


@protected.get("/galleries/{gid}")
def galleries_get(gid: int, db=Depends(get_db)):
    return gallery_admin(db, _gallery(db, gid), images=True)


@protected.post("/galleries")
def galleries_create(b: GalleryIn, db=Depends(get_db)):
    if len(b.password) < 8:
        raise HTTPException(422, "Choose a password of at least 8 characters for the gallery.")
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"
    slug = "".join(secrets.choice(alphabet) for _ in range(10))
    cur = db.execute("INSERT INTO client_galleries(slug,title,client_name,pw_hash,expires_at,allow_download,allow_favourites,active)"
                     " VALUES(?,?,?,?,?,?,?,?)", (slug, txt(b.title, 140), txt(b.client_name, 140), hash_password(b.password),
                     b.expires_at, int(b.allow_download), int(b.allow_favourites), int(b.active)))
    return gallery_admin(db, _gallery(db, cur.lastrowid), images=True)


@protected.put("/galleries/{gid}")
def galleries_update(gid: int, b: GalleryIn, db=Depends(get_db)):
    _gallery(db, gid)
    if b.password and len(b.password) < 8:
        raise HTTPException(422, "Choose a password of at least 8 characters for the gallery.")
    db.execute("UPDATE client_galleries SET title=?,client_name=?,expires_at=?,allow_download=?,allow_favourites=?,active=? WHERE id=?",
               (txt(b.title, 140), txt(b.client_name, 140), b.expires_at, int(b.allow_download), int(b.allow_favourites), int(b.active), gid))
    if b.password:
        db.execute("UPDATE client_galleries SET pw_hash=? WHERE id=?", (hash_password(b.password), gid))
        db.execute("DELETE FROM gallery_sessions WHERE gallery_id=?", (gid,))  # sign out existing viewers
    return gallery_admin(db, _gallery(db, gid), images=True)


@protected.delete("/galleries/{gid}")
def galleries_delete(gid: int, db=Depends(get_db)):
    _gallery(db, gid)
    db.execute("DELETE FROM client_galleries WHERE id=?", (gid,))
    shutil.rmtree(cfg.private_gallery_dir / str(gid), ignore_errors=True)
    return {"ok": True}


@protected.post("/galleries/{gid}/images")
def gallery_images_upload(gid: int, files: list[UploadFile] = File(...), db=Depends(get_db)):
    _gallery(db, gid)
    if len(files) > 60:
        raise HTTPException(400, "Please upload at most 60 photos at a time.")
    pos = db.execute("SELECT COALESCE(MAX(position),-1)+1 FROM gallery_images WHERE gallery_id=?", (gid,)).fetchone()[0]
    for f in files:
        fname, w, h = save_gallery_image(gid, read_upload(f), f.filename or "photo")
        db.execute("INSERT INTO gallery_images(gallery_id,filename,original_name,width,height,position) VALUES(?,?,?,?,?,?)",
                   (gid, fname, txt(f.filename or "", 120), w, h, pos))
        pos += 1
    return gallery_admin(db, _gallery(db, gid), images=True)


@protected.delete("/galleries/{gid}/images/{iid}")
def gallery_image_delete(gid: int, iid: int, db=Depends(get_db)):
    r = db.execute("SELECT filename FROM gallery_images WHERE id=? AND gallery_id=?", (iid, gid)).fetchone()
    if not r:
        raise HTTPException(404, "Photo not found.")
    stem = r["filename"].rsplit(".", 1)[0]
    d = cfg.private_gallery_dir / str(gid)
    for n in (r["filename"], stem + "_web.jpg", stem + "_thumb.jpg"):
        (d / n).unlink(missing_ok=True)
    db.execute("DELETE FROM gallery_images WHERE id=?", (iid,))
    return gallery_admin(db, _gallery(db, gid), images=True)


# ================= settings =================
SETTING_KEYS = ["stat_weddings", "stat_countries", "stat_years", "stat_moments",
                "social_instagram", "social_facebook", "social_youtube", "social_justdial", "social_setmywed"]


@protected.get("/settings")
def settings_get(db=Depends(get_db)):
    return {k: get_setting(db, k) for k in SETTING_KEYS}


@protected.put("/settings")
def settings_put(body: dict, db=Depends(get_db)):
    clean = {}
    for k, v in body.items():
        if k not in SETTING_KEYS:
            continue
        v = txt(str(v), 200)
        if k.startswith("social_") and v and not re.match(r"^https://[^\s\"'<>]+$", v):
            raise HTTPException(422, "Social links must start with https://")
        clean[k] = v
    for k, v in clean.items():  # validate everything first, then write: no partial saves
        set_setting(db, k, v)
    return {k: get_setting(db, k) for k in SETTING_KEYS}


router.include_router(protected)
