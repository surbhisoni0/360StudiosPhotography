import json
import secrets
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request

from .config import cfg
from .db import get_db, get_setting, rows
from .models import BookingIn, ContactIn, NewsletterIn, EVENT_TYPES, STYLES, LOCATION_TYPES
from .security import client_ip, limiter

router = APIRouter(prefix="/api")
SOCIALS = ("instagram", "facebook", "youtube", "justdial", "setmywed")


def project_dict(db, p):
    imgs = rows(db.execute("SELECT id,url,alt,position FROM project_images WHERE project_id=? ORDER BY position,id", (p["id"],)))
    urls = [i["url"] for i in imgs]
    return {
        "id": p["slug"], "slug": p["slug"], "title": p["title"], "couple": p["couple"] or p["title"],
        "category": p["category"], "year": p["year"], "date": p["date_text"], "location": p["location"],
        "description": p["description"], "featured": bool(p["featured"]),
        "placement": [x for x in p["placement"].split(",") if x], "album_count": p["album_count"],
        "image": urls[0] if urls else "", "detail": urls[1] if len(urls) > 1 else "",
        "images": urls, "image_items": [{"url": i["url"], "alt": i["alt"]} for i in imgs],
    }


def published_projects(db):
    """Projects with no image are never published: a card without a photo would be an empty card."""
    ps = db.execute("SELECT * FROM projects WHERE published=1 ORDER BY sort_order,id").fetchall()
    return [d for d in (project_dict(db, p) for p in ps) if d["image"]]


def booking_ref(db):
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        ref = "360-" + "".join(secrets.choice(alphabet) for _ in range(8))
        if not db.execute("SELECT 1 FROM bookings WHERE ref=?", (ref,)).fetchone():
            return ref


def whatsapp_text(b: dict, ref: str) -> str:
    lines = ["Hello 360 Studios, I'd like to enquire about a shoot.", f"Reference: {ref}", f"Name: {b['name']}"]
    lines.append("Shoot: " + " · ".join(x for x in (b["event_type"], b["style"]) if x))
    if b["location"] or b["location_type"]:
        lines.append("Location: " + ", ".join(x for x in (b["location"], b["location_type"]) if x))
    lines.append("Date: " + (b["event_date"] or "Not fixed yet") + (" (flexible)" if b["date_flexible"] else ""))
    if b["budget"]:
        lines.append(f"Budget: {b['budget']}")
    if b["package_name"]:
        lines.append(f"Package of interest: {b['package_name']}")
    if b["message"]:
        lines.append(f"Notes: {b['message'][:500]}")
    return "\n".join(lines)


def whatsapp_url(text: str) -> str:
    return f"https://wa.me/{cfg.whatsapp}?text={quote(text[:1400])}"


@router.get("/site")
def site(db=Depends(get_db)):
    pk = db.execute("SELECT COUNT(*) c FROM packages WHERE active=1").fetchone()["c"]
    priced = db.execute("SELECT COUNT(*) c FROM packages WHERE active=1 AND price_amount IS NOT NULL").fetchone()["c"]
    return {
        "whatsapp": cfg.whatsapp,
        "social": {k: get_setting(db, "social_" + k) for k in SOCIALS},
        "analytics": {"ga4": cfg.ga4, "plausible_domain": cfg.plausible_domain, "plausible_src": cfg.plausible_src},
        "assistant_enabled": cfg.ai_enabled,
        "packages": pk, "priced_packages": priced,
        "options": {"event_types": EVENT_TYPES, "styles": STYLES, "location_types": LOCATION_TYPES},
    }


@router.get("/stats")
def stats(db=Depends(get_db)):
    return {k: get_setting(db, "stat_" + k) for k in ("weddings", "countries", "years", "moments")}


@router.get("/projects")
def projects(db=Depends(get_db)):
    return published_projects(db)


@router.get("/projects/{slug}")
def project(slug: str, db=Depends(get_db)):
    p = db.execute("SELECT * FROM projects WHERE slug=? AND published=1", (slug,)).fetchone()
    d = project_dict(db, p) if p else None
    if not d or not d["image"]:
        raise HTTPException(404, "Project not found.")
    return d


@router.get("/journal")
def journal(db=Depends(get_db)):
    out = []
    for j in db.execute("SELECT * FROM journal WHERE published=1 ORDER BY sort_order,id").fetchall():
        out.append({"id": j["slug"], "slug": j["slug"], "title": j["title"], "category": j["category"],
                    "date": j["date_text"], "read": j["read_text"], "excerpt": j["excerpt"],
                    "image": j["image"], "featured": bool(j["featured"])})
    return out


@router.get("/packages")
def packages(db=Depends(get_db)):
    pk = []
    for r in db.execute("SELECT * FROM packages WHERE active=1 ORDER BY sort_order,id").fetchall():
        pk.append({"id": r["id"], "name": r["name"], "tagline": r["tagline"], "price_amount": r["price_amount"],
                   "price_unit": r["price_unit"], "currency": r["currency"], "features": json.loads(r["features"] or "[]"),
                   "highlight": bool(r["highlight"])})
    ad = rows(db.execute("SELECT id,name,price_amount FROM addons WHERE active=1 ORDER BY id"))
    return {"packages": pk, "addons": ad}


def _rate(request, bucket, limit=10):
    limiter.check(f"{bucket}:{client_ip(request)}", limit, 3600, "submissions")


@router.post("/contact")
def contact(data: ContactIn, request: Request, db=Depends(get_db)):
    _rate(request, "contact")
    if data.website:
        return {"ok": True, "message": "Thank you! We'll be in touch soon."}
    db.execute("INSERT INTO enquiries(kind,name,email,phone,message) VALUES('contact',?,?,?,?)",
               (data.name, data.email, data.phone, data.message))
    return {"ok": True, "message": "Thank you! Your enquiry has reached 360 Studios. We'll be in touch soon."}


@router.post("/newsletter")
def newsletter(data: NewsletterIn, request: Request, db=Depends(get_db)):
    _rate(request, "news")
    if data.website:
        return {"ok": True, "message": "Thank you for subscribing."}
    if not db.execute("SELECT 1 FROM enquiries WHERE kind='newsletter' AND email=?", (data.email,)).fetchone():
        db.execute("INSERT INTO enquiries(kind,name,email,status) VALUES('newsletter','',?,'subscribed')", (data.email,))
    return {"ok": True, "message": "Thank you for subscribing."}


@router.post("/booking")
def booking(data: BookingIn, request: Request, db=Depends(get_db)):
    _rate(request, "booking")
    if data.website:
        return {"ok": True, "message": "Thank you! Your request has been received.", "ref": "", "whatsapp_url": ""}
    pkg_name = ""
    if data.package_id is not None:
        pk = db.execute("SELECT name FROM packages WHERE id=? AND active=1", (data.package_id,)).fetchone()
        if not pk:
            raise HTTPException(422, "The selected package is no longer available.")
        pkg_name = pk["name"]
    ref = booking_ref(db)
    b = data.model_dump()
    b["package_name"] = pkg_name
    db.execute(
        "INSERT INTO bookings(ref,name,email,phone,event_date,date_flexible,event_type,style,location,location_type,"
        "budget,package_id,package_name,message,source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (ref, data.name, data.email, data.phone, data.event_date, int(data.date_flexible), data.event_type, data.style,
         data.location, data.location_type, data.budget, data.package_id, pkg_name, data.message, data.source))
    return {"ok": True, "ref": ref, "whatsapp_url": whatsapp_url(whatsapp_text(b, ref)),
            "message": f"Thank you! Your request has been received. Your reference is {ref}. "
                       "The studio will confirm availability with you directly."}
