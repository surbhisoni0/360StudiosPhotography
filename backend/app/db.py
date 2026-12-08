"""SQLite access (stdlib only). One short-lived connection per request."""
import sqlite3
from .config import cfg

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS admins (
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS admin_sessions (
  token_hash TEXT PRIMARY KEY, admin_id INTEGER NOT NULL REFERENCES admins(id) ON DELETE CASCADE,
  csrf TEXT NOT NULL, expires_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, couple TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT 'Wedding', year INTEGER, date_text TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '',
  featured INTEGER NOT NULL DEFAULT 0, published INTEGER NOT NULL DEFAULT 1,
  placement TEXT NOT NULL DEFAULT '', album_count INTEGER, sort_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS project_images (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  url TEXT NOT NULL, filename TEXT, alt TEXT NOT NULL DEFAULT '', position INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS journal (
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, category TEXT NOT NULL DEFAULT '',
  date_text TEXT NOT NULL DEFAULT '', read_text TEXT NOT NULL DEFAULT '', excerpt TEXT NOT NULL DEFAULT '',
  image TEXT NOT NULL DEFAULT '', featured INTEGER NOT NULL DEFAULT 0, published INTEGER NOT NULL DEFAULT 1,
  sort_order INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS packages (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, tagline TEXT NOT NULL DEFAULT '',
  price_amount INTEGER, price_unit TEXT NOT NULL DEFAULT 'flat', currency TEXT NOT NULL DEFAULT 'INR',
  features TEXT NOT NULL DEFAULT '[]', highlight INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1, sort_order INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS addons (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, price_amount INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS enquiries (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'contact', name TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL, phone TEXT NOT NULL DEFAULT '', message TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'new', notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL,
  phone TEXT NOT NULL DEFAULT '', event_date TEXT NOT NULL DEFAULT '', date_flexible INTEGER NOT NULL DEFAULT 0,
  event_type TEXT NOT NULL DEFAULT 'Wedding', style TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '', location_type TEXT NOT NULL DEFAULT '',
  budget TEXT NOT NULL DEFAULT '', package_id INTEGER, package_name TEXT NOT NULL DEFAULT '',
  message TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT 'form',
  status TEXT NOT NULL DEFAULT 'pending', notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS client_galleries (
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, client_name TEXT NOT NULL DEFAULT '',
  pw_hash TEXT NOT NULL, expires_at TEXT NOT NULL DEFAULT '', allow_download INTEGER NOT NULL DEFAULT 0,
  allow_favourites INTEGER NOT NULL DEFAULT 1, active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS gallery_images (
  id INTEGER PRIMARY KEY, gallery_id INTEGER NOT NULL REFERENCES client_galleries(id) ON DELETE CASCADE,
  filename TEXT NOT NULL, original_name TEXT NOT NULL DEFAULT '', width INTEGER, height INTEGER,
  position INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS gallery_favourites (
  image_id INTEGER PRIMARY KEY REFERENCES gallery_images(id) ON DELETE CASCADE,
  gallery_id INTEGER NOT NULL REFERENCES client_galleries(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS gallery_sessions (
  token_hash TEXT PRIMARY KEY, gallery_id INTEGER NOT NULL REFERENCES client_galleries(id) ON DELETE CASCADE,
  expires_at REAL NOT NULL);
"""


def connect():
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(cfg.db_path), timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def get_db():
    """FastAPI dependency."""
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    conn = connect()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def get_setting(db, key, default=""):
    r = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def set_setting(db, key, value):
    db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (key, value))