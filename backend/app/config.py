"""Runtime configuration, read from environment variables (and an optional backend/.env file)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv():
    f = BASE_DIR / ".env"
    if not f.is_file():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _bool(v):
    return str(v).strip().lower() in ("1", "true", "yes", "on")


class Config:
    def __init__(self):
        self.reload()

    def reload(self):
        _load_dotenv()
        e = lambda k, d="": os.environ.get(k, d).strip()
        self.frontend_dir = self._find_frontend(e("FRONTEND_DIR"))
        self.data_dir = Path(e("STUDIO_DATA_DIR") or BASE_DIR / "data").resolve()
        if os.environ.get("VERCEL") and not e("STUDIO_DATA_DIR"):
            # Vercel's disk is read-only except /tmp (temporary: wiped on cold starts).
            tmp = Path("/tmp/studio-data")
            if not (tmp / "studio.db").exists():
                import shutil
                tmp.mkdir(parents=True, exist_ok=True)
                if (BASE_DIR / "data" / "studio.db").is_file():
                    shutil.copy(BASE_DIR / "data" / "studio.db", tmp / "studio.db")
            self.data_dir = tmp
        self.site_url = (e("SITE_URL") or "https://360-studios-photography.vercel.app").rstrip("/")
        self.admin_username = e("ADMIN_USERNAME")
        self.admin_password = os.environ.get("ADMIN_PASSWORD", "")
        self.cookie_secure = _bool(e("COOKIE_SECURE"))
        self.trust_proxy = _bool(e("TRUST_PROXY"))
        self.max_upload_mb = int(e("MAX_UPLOAD_MB") or 25)
        self.whatsapp = "".join(ch for ch in e("WHATSAPP_NUMBER", "919079237738") if ch.isdigit())
        self.ai_provider = (e("AI_PROVIDER") or "anthropic").lower()
        self.ai_key = e("AI_API_KEY")
        self.ai_model = e("AI_MODEL")
        self.ai_base_url = e("AI_BASE_URL").rstrip("/")
        self.ga4 = e("GA4_MEASUREMENT_ID")
        self.plausible_domain = e("PLAUSIBLE_DOMAIN")
        self.plausible_src = e("PLAUSIBLE_SRC") or "https://plausible.io/js/script.js"
        self.cors_origins = [o.strip() for o in e("CORS_ORIGINS").split(",") if o.strip()]

    @staticmethod
    def _find_frontend(explicit=""):
        """Find the frontend-static folder (its location differs on hosts like Vercel)."""
        if explicit:
            return Path(explicit).resolve()
        cands = [BASE_DIR.parent / "frontend-static", Path.cwd() / "frontend-static",
                 BASE_DIR / "frontend-static", Path("/var/task/frontend-static")]
        for up in list(BASE_DIR.parents)[:5]:
            cands.append(up / "frontend-static")
        for c in cands:
            if (c / "index.html").is_file():
                return c.resolve()
        return (BASE_DIR.parent / "frontend-static").resolve()

    @property
    def db_path(self):
        return self.data_dir / "studio.db"

    @property
    def public_upload_dir(self):
        return self.data_dir / "uploads" / "portfolio"

    @property
    def private_gallery_dir(self):
        return self.data_dir / "private" / "galleries"

    @property
    def ai_enabled(self):
        return bool(self.ai_key and self.ai_model)


cfg = Config()
