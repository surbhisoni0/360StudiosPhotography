import io
import os
import sys
import tempfile
from pathlib import Path

import pytest

# Configure BEFORE the app is imported (static mounts and DB paths are read at import time).
_tmp = tempfile.mkdtemp(prefix="studio-test-")
os.environ.update({
    "STUDIO_DATA_DIR": _tmp, "ADMIN_USERNAME": "owner", "ADMIN_PASSWORD": "correct-horse-battery",
    "SITE_URL": "https://studio.example", "AI_API_KEY": "", "AI_MODEL": "", "GA4_MEASUREMENT_ID": "",
    "PLAUSIBLE_DOMAIN": "", "WHATSAPP_NUMBER": "919079237738",
})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.config import cfg  # noqa: E402
from app.main import app  # noqa: E402
from app.security import limiter  # noqa: E402


@pytest.fixture(scope="session")
def _client():
    with TestClient(app, base_url="https://testserver") as c:
        yield c


@pytest.fixture()
def client(_client):
    limiter.reset()
    _client.cookies.clear()
    _client.headers.pop("X-CSRF-Token", None)
    cfg.ai_key, cfg.ai_model, cfg.ai_base_url, cfg.ai_provider = "", "", "", "anthropic"
    cfg.max_upload_mb = 25
    return _client


@pytest.fixture()
def admin(client):
    r = client.post("/api/admin/login", json={"username": "owner", "password": "correct-horse-battery"})
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = r.json()["csrf"]
    yield client
    client.headers.pop("X-CSRF-Token", None)


def jpeg_bytes(color=(180, 120, 90), size=(1200, 800), fmt="JPEG"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()
