"""First-run seed. Contains ONLY content that already existed in the original frontend code
(js/script.js arrays + about.html stats). Nothing here is newly invented.
Stock placeholder photos are the same Unsplash/Pexels URLs the original site used."""
from .db import set_setting


def U(pid):
    return f"https://images.unsplash.com/photo-{pid}?crop=entropy&cs=srgb&fm=jpg&w=1600&q=85"


def P(pid):
    return f"https://images.pexels.com/photos/{pid}/pexels-photo-{pid}.jpeg?auto=compress&cs=tinysrgb&w=1600"


# Same order/IDs as the IMAGES array in the original js/script.js
IMAGES = [
    "/images/client-photos/wedding/wedding-01.jpg",
    "/images/client-photos/wedding/wedding-02.jpg",
    "/images/client-photos/wedding/wedding-03.jpg",
    "/images/client-photos/wedding/wedding-04.jpg",
    "/images/client-photos/wedding/wedding-05.jpg",
    "/images/client-photos/wedding/wedding-06.jpg",
    "/images/client-photos/wedding/wedding-07.jpg",
    "/images/client-photos/wedding/wedding-08.jpg",
    "/images/client-photos/wedding/wedding-09.jpg",
    "/images/client-photos/wedding/wedding-10.jpg",
    "/images/client-photos/wedding/wedding-11.jpg",
    "/images/client-photos/wedding/wedding-12.jpg",
    "/images/client-photos/wedding/wedding-13.jpg",
    "/images/client-photos/wedding/wedding-14.jpg",
    "/images/client-photos/wedding/wedding-15.jpg",
    "/images/client-photos/wedding/wedding-16.jpg",
    "/images/client-photos/wedding/wedding-17.jpg",
    "/images/client-photos/wedding/wedding-18.jpg",
    "/images/client-photos/wedding/wedding-19.jpg",
    "/images/client-photos/wedding/wedding-20.jpg",
    "/images/client-photos/wedding/wedding-21.jpg",
    "/images/client-photos/wedding/wedding-22.jpg",
    "/images/client-photos/wedding/wedding-23.jpg",
    "/images/client-photos/wedding/wedding-24.jpg"
]

# (slug, title, couple, category, year, location, album_count, placement, featured, [image indexes])
# placement = where it appeared on the original home page: "vision" (Discover our Vision),
# "pfolio" (Our Portfolio strip), "albums" (Recent Albums).
PROJECTS = [
    ("wedding-photography", "Wedding Photography", "Wedding Collection", "Wedding", None, "", None, "vision,pfolio", 1, [0]),
    ("jewellery-photography", "Jewellery Photography", "Jewellery Collection", "Jewellery", None, "", None, "pfolio", 0, [1]),
    ("product-photography", "Product Photography", "Product Collection", "Product", None, "", None, "pfolio", 0, [2]),
]

JOURNAL = [
    ("the-art-of-slow-living", "The Art of Slow Living", "Inspiration", "Feb 10, 2026", 7, 1),
    ("a-minimalist-union-in-kerala", "A Minimalist Union in Kerala", "Real Weddings", "Jan 28, 2026", 3, 0),
    ("capturing-raw-emotion", "Capturing Raw Emotion", "Behind the Scenes", "Jan 15, 2026", 15, 0),
]


def seed_if_empty(db):
    if db.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone():
        return
    for i, (slug, title, couple, cat, year, loc, count, place, feat, imgs) in enumerate(PROJECTS):
        cur = db.execute(
            "INSERT INTO projects(slug,title,couple,category,year,location,album_count,placement,featured,sort_order)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)", (slug, title, couple, cat, year, loc, count, place, feat, i))
        for pos, idx in enumerate(imgs):
            alt = f"{couple} wedding" + (f", {loc}" if loc else "") + (f" - photo {pos + 1}" if len(imgs) > 1 else "")
            db.execute("INSERT INTO project_images(project_id,url,alt,position) VALUES(?,?,?,?)",
                       (cur.lastrowid, IMAGES[idx], alt, pos))
    for i, (slug, title, cat, date, img, feat) in enumerate(JOURNAL):
        db.execute("INSERT INTO journal(slug,title,category,date_text,image,featured,sort_order) VALUES(?,?,?,?,?,?,?)",
                   (slug, title, cat, date, IMAGES[img], feat, i))
    # Only figures the original About page already states. The others stay blank on purpose
    # (the portfolio page hides a stat with no value) - fill them in from the admin Settings tab.
    set_setting(db, "stat_weddings", "250+")
    set_setting(db, "stat_years", "6+")
    set_setting(db, "stat_countries", "")
    set_setting(db, "stat_moments", "")
    for k in ("instagram", "facebook", "youtube", "justdial", "setmywed"):
        set_setting(db, "social_" + k, "")
    set_setting(db, "seeded", "1")


def migrate_supplied_photo_collections(db):
    """Replace only the known demo portfolio rows with the user's supplied photo collections."""
    from pathlib import Path

    base = "/images/client-photos"
    wedding = [f"{base}/wedding/wedding-{i:02d}.jpg" for i in range(1, 65)]
    jewellery = [f"{base}/jewellery/jewellery-{i:02d}.jpg" for i in range(1, 8)]
    product = [f"{base}/product/product-{i:02d}.jpg" for i in range(1, 4)]
    collections = [
        ("wedding-photography", "Wedding Photography", "Wedding Collection", "Wedding",
         "A selection of wedding photographs from the 360 Studios collection.", "vision,pfolio", 1, wedding),
        ("jewellery-photography", "Jewellery Photography", "Jewellery Collection", "Jewellery",
         "Jewellery photography from the 360 Studios collection.", "pfolio", 0, jewellery),
        ("product-photography", "Product Photography", "Product Collection", "Product",
         "Product photography from the 360 Studios collection.", "pfolio", 0, product),
    ]
    allowed = {
        "uttam-and-vaishnavi", "arun-and-priyanka", "tanya-and-kartik", "tej-and-preet",
        "ethereal-rajasthan", "coastal-romance", "heritage-soul", "royal-whimsy",
        "eternal-union", "vintage-vows", "sunkissed-love",
        "wedding-photography", "jewellery-photography", "product-photography",
    }
    existing = db.execute("SELECT id,slug FROM projects").fetchall()
    # Do not overwrite projects created by an administrator or client.
    if any(row["slug"] not in allowed for row in existing):
        return
    if len(existing) == 3 and {row["slug"] for row in existing} == {
        "wedding-photography", "jewellery-photography", "product-photography"
    }:
        counts = {row["slug"]: db.execute(
            "SELECT COUNT(*) FROM project_images WHERE project_id=?", (row["id"],)
        ).fetchone()[0] for row in existing}
        if counts == {"wedding-photography": 64, "jewellery-photography": 7, "product-photography": 3}:
            return

    db.execute("DELETE FROM project_images")
    db.execute("DELETE FROM projects")
    for order, (slug, title, couple, category, description, placement, featured, urls) in enumerate(collections):
        cur = db.execute(
            "INSERT INTO projects(slug,title,couple,category,year,date_text,location,description,featured,published,placement,album_count,sort_order) "
            "VALUES(?,?,?,?,NULL,'','',?,?,1,?,NULL,?)",
            (slug, title, couple, category, description, featured, placement, order),
        )
        for pos, url in enumerate(urls):
            db.execute(
                "INSERT INTO project_images(project_id,url,alt,position) VALUES(?,?,?,?)",
                (cur.lastrowid, url, f"{category} photograph {pos + 1} by 360 Studios", pos),
            )

    journal_images = [wedding[37], wedding[41], wedding[53]]
    for idx, row in enumerate(db.execute("SELECT id FROM journal ORDER BY sort_order,id").fetchall()[:3]):
        db.execute("UPDATE journal SET image=? WHERE id=?", (journal_images[idx], row["id"]))
