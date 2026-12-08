import io
import json
import os
import threading
import zipfile
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from app.config import cfg
from conftest import jpeg_bytes

FUTURE = (date.today() + timedelta(days=120)).isoformat()
XHR = {"X-Requested-With": "studio"}
ADMIN_PW = {"username": "owner", "password": "correct-horse-battery"}


# ======================= public content =======================
def test_seed_uses_supplied_photo_collections(client):
    ps = client.get("/api/projects").json()
    assert len(ps) == 3
    assert {p["slug"] for p in ps} == {
        "wedding-photography", "jewellery-photography", "product-photography"
    }
    assert all(p["image"].startswith("/images/client-photos/") for p in ps)
    counts = {p["slug"]: len(p["images"]) for p in ps}
    assert counts == {
        "wedding-photography": 64,
        "jewellery-photography": 7,
        "product-photography": 3,
    }


def test_project_detail_and_404(client):
    detail = client.get("/api/projects/wedding-photography").json()
    assert detail["title"] == "Wedding Photography"
    assert len(detail["images"]) == 64
    assert client.get("/api/projects/nope").status_code == 404
    assert client.get("/api/projects/../../etc/passwd").status_code in (404, 422)


def test_projects_without_images_are_never_published(admin):
    p = admin.post("/api/admin/projects", json={"title": "Imageless", "published": True}).json()
    assert "imageless" not in [x["slug"] for x in admin.get("/api/projects").json()]  # would be an empty card
    assert admin.get("/api/projects/imageless").status_code == 404
    admin.delete(f"/api/admin/projects/{p['id']}")


def test_stats_only_contains_figures_from_original_about_page(client):
    s = client.get("/api/stats").json()
    assert s["weddings"] == "250+" and s["years"] == "6+"
    assert s["countries"] == "" and s["moments"] == ""  # never invented


def test_journal(client):
    j = client.get("/api/journal").json()
    assert j[0]["title"] == "The Art of Slow Living" and j[0]["featured"]


def test_site_config_exposes_no_secrets(client):
    cfg.ai_key, cfg.ai_model = "sk-SECRET-123", "m"
    body = client.get("/api/site").text
    assert "sk-SECRET" not in body and json.loads(body)["assistant_enabled"] is True


# ======================= forms =======================
def test_contact_ok_and_validation(client):
    ok = client.post("/api/contact", json={"name": "Asha", "email": "Asha@Example.com", "message": "Hello"})
    assert ok.status_code == 200 and ok.json()["ok"]
    bad = client.post("/api/contact", json={"name": "Asha", "email": "nope", "message": "x"})
    assert bad.status_code == 422 and bad.json()["detail"][0]["msg"] == "Please enter a valid email address."
    assert client.post("/api/contact", json={"name": "", "email": "a@b.co"}).json()["detail"][0]["msg"] == "Please enter your name."
    assert client.post("/api/contact", json={"name": "A", "email": "a@b.co", "phone": "abc"}).status_code == 422
    assert client.post("/api/contact", json={"name": "A" * 500, "email": "a@b.co"}).status_code == 422


def test_honeypot_is_silent_and_not_stored(admin):
    before = len(admin.get("/api/admin/enquiries").json()["items"])
    r = admin.post("/api/contact", json={"name": "Bot", "email": "bot@spam.com", "website": "http://spam"})
    assert r.status_code == 200
    assert len(admin.get("/api/admin/enquiries").json()["items"]) == before


def test_newsletter_dedupes(admin):
    for _ in range(2):
        assert admin.post("/api/newsletter", json={"email": "fan@example.com"}).json()["ok"]
    subs = [x for x in admin.get("/api/admin/enquiries?kind=newsletter").json()["items"] if x["email"] == "fan@example.com"]
    assert len(subs) == 1
    assert admin.post("/api/newsletter", json={"email": "bad"}).status_code == 422


def test_booking_planner_payload_and_whatsapp_link(client):
    r = client.post("/api/booking", json={
        "name": "Riya Sharma", "email": "riya@example.com", "phone": "+91 98765 43210", "event_type": "Destination Wedding",
        "style": "Cinematic", "location": "Udaipur", "location_type": "Elsewhere in India", "event_date": FUTURE,
        "budget": "INR 5,00,000", "message": "Lake palace & sunset", "source": "planner"})
    assert r.status_code == 200
    j = r.json()
    assert j["ref"].startswith("360-") and len(j["ref"]) == 12
    u = urlparse(j["whatsapp_url"])
    assert u.netloc == "wa.me" and u.path == "/919079237738"
    text = parse_qs(u.query)["text"][0]
    for needle in (j["ref"], "Riya Sharma", "Destination Wedding · Cinematic", "Udaipur", FUTURE, "INR 5,00,000", "Lake palace & sunset"):
        assert needle in text
    assert "\n" not in j["whatsapp_url"]


@pytest.mark.parametrize("patch,msg", [
    ({"event_date": "2001-01-01"}, "past"), ({"event_date": "31-12-2030"}, "valid date"),
    ({"event_type": "Alien Abduction"}, "listed event"), ({"style": "Vaporwave"}, "listed style"),
    ({"location_type": "Mars"}, "listed location"), ({"package_id": 99999}, "no longer available"),
])
def test_booking_validation(client, patch, msg):
    r = client.post("/api/booking", json={"name": "A", "email": "a@b.co", **patch})
    assert r.status_code == 422 and msg in r.json()["detail"][0]["msg"]


def test_form_rate_limit(client):
    codes = [client.post("/api/booking", json={"name": "A", "email": "a@b.co"}).status_code for _ in range(12)]
    assert codes[:10] == [200] * 10 and codes[10] == 429


# ======================= admin auth / permissions =======================
ADMIN_ROUTES = [("get", "/api/admin/me"), ("get", "/api/admin/dashboard"), ("get", "/api/admin/projects"),
                ("post", "/api/admin/projects"), ("get", "/api/admin/enquiries"), ("get", "/api/admin/bookings"),
                ("get", "/api/admin/packages"), ("get", "/api/admin/galleries"), ("post", "/api/admin/galleries"),
                ("get", "/api/admin/settings"), ("put", "/api/admin/settings"), ("delete", "/api/admin/projects/1"),
                ("get", "/api/admin/journal"), ("post", "/api/admin/media")]


@pytest.mark.parametrize("method,path", ADMIN_ROUTES)
def test_admin_routes_require_login(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_login_wrong_and_right(client):
    assert client.post("/api/admin/login", json={"username": "owner", "password": "wrong"}).status_code == 401
    assert client.post("/api/admin/login", json={"username": "ghost", "password": "wrong"}).status_code == 401
    r = client.post("/api/admin/login", json=ADMIN_PW)
    assert r.status_code == 200
    ck = r.headers["set-cookie"].lower()
    assert "httponly" in ck and "samesite=strict" in ck
    assert client.get("/api/admin/me").json()["username"] == "owner"


def test_csrf_enforced_on_writes(client):
    r = client.post("/api/admin/login", json=ADMIN_PW)
    p = {"title": "No CSRF"}
    assert client.post("/api/admin/projects", json=p).status_code == 403
    assert client.post("/api/admin/projects", json=p, headers={"X-CSRF-Token": "forged"}).status_code == 403
    ok = client.post("/api/admin/projects", json=p, headers={"X-CSRF-Token": r.json()["csrf"]})
    assert ok.status_code == 200
    client.delete(f"/api/admin/projects/{ok.json()['id']}", headers={"X-CSRF-Token": r.json()["csrf"]})


def test_logout_invalidates_session(admin):
    assert admin.get("/api/admin/me").status_code == 200
    admin.post("/api/admin/logout")
    assert admin.get("/api/admin/me").status_code == 401


def test_login_brute_force_locked(client):
    codes = [client.post("/api/admin/login", json={"username": "owner", "password": f"bad{i}"}).status_code for i in range(8)]
    assert codes[:6] == [401] * 6 and codes[6] == 429
    assert client.post("/api/admin/login", json=ADMIN_PW).status_code == 429  # locked even for the right password


def test_client_gallery_cookie_is_not_admin(client, admin):
    g = admin.post("/api/admin/galleries", json={"title": "T", "password": "longenough1"}).json()
    admin.cookies.delete("studio_admin")
    client.post(f"/api/client/{g['slug']}/unlock", json={"password": "longenough1"}, headers=XHR)
    assert client.get("/api/admin/dashboard").status_code == 401


# ======================= admin: projects & images =======================
def test_project_crud_and_image_upload(admin):
    p = admin.post("/api/admin/projects", json={"title": "Mira & Dev", "couple": "Mira & Dev", "category": "Traditional",
                                                "year": 2025, "location": "Jaipur", "placement": ["albums", "bogus"]}).json()
    assert p["slug"] == "mira-and-dev" and p["placement"] == ["albums"]
    r = admin.post(f"/api/admin/projects/{p['id']}/images", files=[("files", ("a.jpg", jpeg_bytes(), "image/jpeg")),
                                                                 ("files", ("b.png", jpeg_bytes(fmt="PNG"), "image/png"))])
    imgs = r.json()["images"]
    assert r.status_code == 200 and len(imgs) == 2 and all(i["url"].startswith("/media/portfolio/") for i in imgs)
    pub = admin.get("/api/projects/mira-and-dev").json()
    assert pub["image"] == imgs[0]["url"] and pub["detail"] == imgs[1]["url"]
    assert admin.get(imgs[0]["url"]).status_code == 200
    assert admin.get(imgs[0]["url"].replace("/portfolio/", "/portfolio/thumb/")).status_code == 200
    ids = [i["id"] for i in imgs][::-1]
    assert [i["id"] for i in admin.put(f"/api/admin/projects/{p['id']}/images-order", json={"ids": ids}).json()["images"]] == ids
    admin.put(f"/api/admin/projects/{p['id']}", json={"title": "Mira & Dev", "published": False})
    assert admin.get("/api/projects/mira-and-dev").status_code == 404
    f = Path(cfg.public_upload_dir) / imgs[0]["url"].rsplit("/", 1)[1]
    assert f.exists()
    assert admin.delete(f"/api/admin/projects/{p['id']}").status_code == 200 and not f.exists()


def test_upload_rejects_fake_and_oversized_images(admin):
    p = admin.post("/api/admin/projects", json={"title": "Upload Tests"}).json()
    url = f"/api/admin/projects/{p['id']}/images"
    r = admin.post(url, files=[("files", ("evil.jpg", b"<?php echo 1; ?>", "image/jpeg"))])
    assert r.status_code == 400 and "not a valid image" in r.json()["detail"][0]["msg"]
    r = admin.post(url, files=[("files", ("x.gif", jpeg_bytes(fmt="GIF"), "image/gif"))])
    assert r.status_code == 400 and "JPEG, PNG or WebP" in r.json()["detail"][0]["msg"]
    cfg.max_upload_mb = 1
    big = jpeg_bytes(size=(3000, 3000)) + os.urandom(1_200_000)
    assert admin.post(url, files=[("files", ("big.jpg", big, "image/jpeg"))]).status_code == 413
    assert all(len(x["images"]) == 0 for x in admin.get("/api/admin/projects").json() if x["id"] == p["id"])
    admin.delete(f"/api/admin/projects/{p['id']}")


def test_remote_image_url_must_be_https(admin):
    p = admin.post("/api/admin/projects", json={"title": "Remote"}).json()
    u = f"/api/admin/projects/{p['id']}/images/url"
    assert admin.post(u, json={"url": "javascript:alert(1)"}).status_code == 422
    assert admin.post(u, json={"url": "http://x.com/a.jpg"}).status_code == 422
    assert admin.post(u, json={"url": "https://x.com/a.jpg", "alt": "A"}).status_code == 200
    admin.delete(f"/api/admin/projects/{p['id']}")


# ======================= admin: enquiries / bookings =======================
def test_enquiry_and_booking_status_workflow(admin):
    admin.post("/api/contact", json={"name": "Neha", "email": "neha@example.com", "message": "Hi there"})
    ref = admin.post("/api/booking", json={"name": "Karan", "email": "k@example.com", "event_date": FUTURE}).json()["ref"]
    d = admin.get("/api/admin/dashboard").json()
    assert d["new_enquiries"] >= 1 and d["pending_bookings"] >= 1
    e = admin.get("/api/admin/enquiries?kind=contact&q=Neha").json()["items"][0]
    assert e["status"] == "new"
    assert admin.patch(f"/api/admin/enquiries/{e['id']}", json={"status": "contacted", "notes": "Called"}).json()["status"] == "contacted"
    assert admin.patch(f"/api/admin/enquiries/{e['id']}", json={"status": "bogus"}).status_code == 422
    b = next(x for x in admin.get("/api/admin/bookings").json()["items"] if x["ref"] == ref)
    assert admin.patch(f"/api/admin/bookings/{b['id']}", json={"status": "confirmed"}).json()["status"] == "confirmed"
    assert admin.patch(f"/api/admin/bookings/{b['id']}", json={"status": "new"}).status_code == 422
    assert [x["ref"] for x in admin.get("/api/admin/bookings?status=confirmed").json()["items"]] == [ref]


def test_xss_payload_is_stored_verbatim(admin):
    admin.post("/api/contact", json={"name": "<img src=x onerror=alert(1)>", "email": "x@y.co", "message": "<script>1</script>"})
    items = admin.get("/api/admin/enquiries?q=img").json()["items"]
    assert items and items[0]["name"].startswith("<img")  # escaping happens on render (checked in the browser tests)


# ======================= packages =======================
def test_packages_and_pricing_only_when_real(admin):
    assert admin.get("/api/packages").json() == {"packages": [], "addons": []}  # nothing invented
    a = admin.post("/api/admin/packages", json={"name": "Essential", "price_amount": 100000, "features": ["One photographer", "  "]}).json()
    b = admin.post("/api/admin/packages", json={"name": "Signature", "tagline": "Most loved", "highlight": True}).json()
    ad = admin.post("/api/admin/addons", json={"name": "Drone", "price_amount": 15000}).json()
    pub = admin.get("/api/packages").json()
    assert [p["name"] for p in pub["packages"]] == ["Essential", "Signature"]
    assert pub["packages"][0]["features"] == ["One photographer"] and pub["packages"][1]["price_amount"] is None
    assert pub["addons"][0]["name"] == "Drone"
    assert admin.get("/api/site").json()["priced_packages"] == 1
    assert admin.post("/api/admin/packages", json={"name": "X", "price_amount": -5}).status_code == 422
    r = admin.post("/api/booking", json={"name": "A", "email": "a@b.co", "package_id": a["id"]}).json()
    assert "Package of interest: Essential" in parse_qs(urlparse(r["whatsapp_url"]).query)["text"][0]
    admin.put(f"/api/admin/packages/{b['id']}", json={"name": "Signature", "active": False})
    assert admin.post("/api/booking", json={"name": "A", "email": "a@b.co", "package_id": b["id"]}).status_code == 422
    for pid in (a["id"], b["id"]):
        admin.delete(f"/api/admin/packages/{pid}")
    admin.delete(f"/api/admin/addons/{ad['id']}")


def test_settings_validation(admin):
    assert admin.put("/api/admin/settings", json={"social_instagram": "javascript:alert(1)"}).status_code == 422
    admin.put("/api/admin/settings", json={"social_instagram": "https://instagram.com/360", "stat_countries": "12", "evil_key": "x"})
    assert admin.get("/api/site").json()["social"]["instagram"] == "https://instagram.com/360"
    assert admin.get("/api/stats").json()["countries"] == "12"
    admin.put("/api/admin/settings", json={"social_instagram": "", "stat_countries": ""})


# ======================= client galleries =======================
def unlock(c, g, pw="pass-word-1"):
    return c.post(f"/api/client/{g['slug']}/unlock", json={"password": pw}, headers=XHR)


@pytest.fixture()
def gallery(admin):
    g = admin.post("/api/admin/galleries", json={"title": "Aarav & Meera", "client_name": "Meera", "password": "pass-word-1"}).json()
    originals = [jpeg_bytes(color=(i * 40, 90, 120), size=(900 + i, 600)) for i in range(3)]
    r = admin.post(f"/api/admin/galleries/{g['id']}/images", files=[("files", (f"IMG_{i}.jpg", b, "image/jpeg")) for i, b in enumerate(originals)])
    assert r.status_code == 200 and r.json()["image_count"] == 3
    g = r.json()
    g["_orig"] = originals
    return g


def test_gallery_requires_password_and_isolated(client, gallery, admin):
    s = gallery["slug"]
    admin.cookies.delete("studio_admin")
    assert client.get(f"/api/client/{s}/meta").json()["title"] == "Aarav & Meera"
    assert "images" not in client.get(f"/api/client/{s}/meta").text
    assert client.get(f"/api/client/{s}/data").status_code == 401
    assert client.get(f"/api/client/{s}/image/1/web").status_code == 401
    assert unlock(client, gallery, "wrong-pass").status_code == 401
    assert client.post(f"/api/client/{s}/unlock", json={"password": "pass-word-1"}).status_code == 403  # no XHR header
    assert unlock(client, gallery).status_code == 200
    d = client.get(f"/api/client/{s}/data").json()
    assert len(d["images"]) == 3 and "download" not in d["images"][0] and d["allow_favourites"]
    img = client.get(d["images"][0]["web"])
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg" and "private" in img.headers["cache-control"]
    assert client.get(d["images"][0]["thumb"]).status_code == 200


def test_gallery_cookie_does_not_open_other_galleries(client, gallery, admin):
    other = admin.post("/api/admin/galleries", json={"title": "Other", "password": "other-pass-1"}).json()
    admin.cookies.delete("studio_admin")
    unlock(client, gallery)
    assert client.get(f"/api/client/{other['slug']}/data").status_code == 401
    assert client.get(f"/api/client/{gallery['slug']}/image/999999/web").status_code == 404


def test_gallery_favourites_and_download_permissions(client, gallery, admin):
    s, iid = gallery["slug"], gallery["images"][0]["id"]
    csrf = admin.headers["X-CSRF-Token"]
    admin.cookies.delete("studio_admin")
    unlock(client, gallery)
    r = client.put(f"/api/client/{s}/favourite/{iid}", json={"favourite": True}, headers=XHR)
    assert r.json() == {"ok": True, "favourite": True, "favourite_count": 1}
    assert client.put(f"/api/client/{s}/favourite/{iid}", json={"favourite": True}).status_code == 403  # CSRF guard
    assert client.get(f"/api/client/{s}/data").json()["images"][0]["favourite"] is True
    assert client.get(f"/api/client/{s}/download/{iid}").status_code == 403  # off by default
    assert client.get(f"/api/client/{s}/download-zip").status_code == 403
    # photographer turns downloads on and favourites off (re-login; the same TestClient holds both cookies)
    r = client.post("/api/admin/login", json=ADMIN_PW)
    h = {"X-CSRF-Token": r.json()["csrf"]}
    client.put(f"/api/admin/galleries/{gallery['id']}", json={"title": "Aarav & Meera", "allow_download": True, "allow_favourites": False}, headers=h)
    dl = client.get(f"/api/client/{s}/download/{iid}")
    assert dl.status_code == 200 and dl.content == gallery["_orig"][0] and "attachment" in dl.headers["content-disposition"]
    assert client.put(f"/api/client/{s}/favourite/{iid}", json={"favourite": False}, headers=XHR).status_code == 403
    assert len(zipfile.ZipFile(io.BytesIO(client.get(f"/api/client/{s}/download-zip").content)).namelist()) == 3
    assert len(zipfile.ZipFile(io.BytesIO(client.get(f"/api/client/{s}/download-zip?favourites=1").content)).namelist()) == 1
    fav = [i for i in client.get(f"/api/admin/galleries/{gallery['id']}").json()["images"] if i["favourite"]]
    assert len(fav) == 1 and fav[0]["id"] == iid  # photographer sees what the client picked


def test_gallery_expiry_inactive_and_password_change(client, gallery, admin):
    s = gallery["slug"]
    base = {"title": "Aarav & Meera", "allow_favourites": True}
    unlock(client, gallery)
    assert client.get(f"/api/client/{s}/data").status_code == 200
    admin.put(f"/api/admin/galleries/{gallery['id']}", json={**base, "password": "brand-new-pass"})
    sess = admin.cookies.get("studio_admin")
    admin.cookies.delete("studio_admin")
    assert client.get(f"/api/client/{s}/data").status_code == 401  # old viewers signed out
    assert unlock(client, gallery).status_code == 401 and unlock(client, gallery, "brand-new-pass").status_code == 200
    admin.cookies.set("studio_admin", sess)
    admin.put(f"/api/admin/galleries/{gallery['id']}", json={**base, "expires_at": (date.today() - timedelta(days=1)).isoformat()})
    assert client.get(f"/api/client/{s}/data").status_code == 410 and client.get(f"/api/client/{s}/meta").status_code == 410
    admin.put(f"/api/admin/galleries/{gallery['id']}", json={**base, "active": False})
    assert client.get(f"/api/client/{s}/meta").status_code == 404


def test_gallery_unlock_brute_force_limited(client, gallery, admin):
    admin.cookies.delete("studio_admin")
    codes = [unlock(client, gallery, f"guess{i}").status_code for i in range(10)]
    assert codes[:8] == [401] * 8 and codes[8] == 429
    assert unlock(client, gallery).status_code == 429


def test_gallery_validation_and_deletion(admin, gallery):
    assert admin.post("/api/admin/galleries", json={"title": "T", "password": "short"}).status_code == 422
    assert admin.post("/api/admin/galleries", json={"title": "T", "password": "longenough1", "expires_at": "tomorrow"}).status_code == 422
    d = Path(cfg.private_gallery_dir) / str(gallery["id"])
    assert any(d.iterdir())
    assert admin.delete(f"/api/admin/galleries/{gallery['id']}").status_code == 200 and not d.exists()
    assert admin.get(f"/api/client/{gallery['slug']}/meta").status_code == 404


# ======================= AI assistant (against a LOCAL MOCK provider - not the real API) =======================
class Mock(BaseHTTPRequestHandler):
    seen = []
    reply = {"content": [{"type": "text", "text": "A candid, editorial style could suit a lakeside wedding."}]}

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Mock.seen.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
        out = json.dumps(Mock.reply).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(out)

    def log_message(self, *a):
        pass


@pytest.fixture()
def mock_ai(client):
    srv = HTTPServer(("127.0.0.1", 0), Mock)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    Mock.seen.clear()
    Mock.reply = {"content": [{"type": "text", "text": "A candid, editorial style could suit a lakeside wedding."}]}
    cfg.ai_key, cfg.ai_model, cfg.ai_base_url = "sk-test-key", "test-model", f"http://127.0.0.1:{srv.server_port}"
    yield Mock
    srv.shutdown()


def test_assistant_off_without_key(client):
    assert client.get("/api/site").json()["assistant_enabled"] is False
    assert client.post("/api/assistant", json={"messages": [{"role": "user", "content": "hi"}]}).status_code == 503


def test_assistant_chat_grounded_and_key_not_leaked(admin, mock_ai):
    admin.post("/api/admin/packages", json={"name": "Heritage", "tagline": "Two-day coverage", "price_amount": 250000})
    r = admin.post("/api/assistant", json={"messages": [{"role": "user", "content": "Which style for a lakeside wedding?"}]})
    assert r.status_code == 200 and "candid" in r.json()["reply"].lower() and "sk-test-key" not in r.text
    seen = mock_ai.seen[-1]
    assert seen["path"] == "/v1/messages" and seen["headers"]["x-api-key"] == "sk-test-key"
    assert "Heritage" in seen["body"]["system"] and "INR 250,000" in seen["body"]["system"]
    assert "Never invent prices" in seen["body"]["system"] and seen["body"]["model"] == "test-model"
    assert seen["body"]["messages"] == [{"role": "user", "content": "Which style for a lakeside wedding?"}]
    for p in admin.get("/api/admin/packages").json()["packages"]:
        admin.delete(f"/api/admin/packages/{p['id']}")


def test_assistant_role_alternation_and_validation(client, mock_ai):
    msgs = [{"role": "assistant", "content": "Hello!"}, {"role": "user", "content": "a"}, {"role": "user", "content": "b"}]
    assert client.post("/api/assistant", json={"messages": msgs}).status_code == 200
    sent = mock_ai.seen[-1]["body"]["messages"]
    assert [m["role"] for m in sent] == ["user"] and sent[0]["content"] == "a\nb"
    assert client.post("/api/assistant", json={"messages": []}).status_code == 422
    assert client.post("/api/assistant", json={"messages": [{"role": "user", "content": "x" * 2500}]}).status_code == 422
    assert client.post("/api/assistant", json={"messages": [{"role": "user", "content": "   "}]}).status_code == 422


def test_assistant_prepare_enquiry_is_validated(client, mock_ai):
    payload = {"shoot_type": "Pre-Wedding", "style": "Vaporwave", "location_type": "Elsewhere in India", "location": "Goa",
               "date": FUTURE, "budget": "2 lakh", "notes": "Beach sunset"}
    mock_ai.reply = {"content": [{"type": "text", "text": "Sure: " + json.dumps(payload)}]}
    r = client.post("/api/assistant", json={"mode": "prepare", "messages": [{"role": "user", "content": "pre-wedding in Goa"},
                                                                          {"role": "assistant", "content": "Lovely!"}]})
    plan = r.json()["plan"]
    assert plan["shoot_type"] == "Pre-Wedding" and plan["style"] == "" and plan["date"] == FUTURE and plan["location"] == "Goa"
    assert [m["role"] for m in mock_ai.seen[-1]["body"]["messages"]] == ["user"]  # one message: valid for Anthropic
    mock_ai.reply = {"content": [{"type": "text", "text": "not json at all"}]}
    assert client.post("/api/assistant", json={"mode": "prepare", "messages": [{"role": "user", "content": "x"}]}).json()["plan"]["style"] == ""


def test_assistant_openai_compatible_path_and_provider_failure(client, mock_ai):
    cfg.ai_provider = "openai"
    mock_ai.reply = {"choices": [{"message": {"content": "Hello from compat"}}]}
    assert client.post("/api/assistant", json={"messages": [{"role": "user", "content": "hi"}]}).json()["reply"] == "Hello from compat"
    seen = mock_ai.seen[-1]
    assert seen["path"] == "/chat/completions" and seen["headers"]["authorization"] == "Bearer sk-test-key"
    assert seen["body"]["messages"][0]["role"] == "system"
    cfg.ai_base_url = "http://127.0.0.1:9"  # nothing listening
    r = client.post("/api/assistant", json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 502 and "unavailable" in r.json()["detail"][0]["msg"] and "sk-test-key" not in r.text


def test_assistant_rate_limited(client, mock_ai):
    codes = [client.post("/api/assistant", json={"messages": [{"role": "user", "content": "hi"}]}).status_code for _ in range(22)]
    assert codes[:20] == [200] * 20 and codes[20] == 429
