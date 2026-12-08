# 360 Studios — Website

An upgraded version of the supplied 360 Studios project. The existing static HTML/CSS/JavaScript frontend and FastAPI backend are retained; the redesign is an additive editorial styling layer with a restored AI assistant client and missing site pages.

## Requirements

- Python 3.10+
- pip

## Run locally (Windows PowerShell)

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set a strong ADMIN_USERNAME and ADMIN_PASSWORD (12+ characters)
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`. The admin console is at `http://127.0.0.1:8000/admin`.

## Run locally (macOS / Linux)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set ADMIN_USERNAME and ADMIN_PASSWORD (12+ characters)
uvicorn app.main:app --reload
```

## Configuration

The backend reads `backend/.env`. Important settings:

- `SITE_URL`: canonical public site URL
- `ADMIN_USERNAME` and `ADMIN_PASSWORD`: admin login; password must be at least 12 characters
- `WHATSAPP_NUMBER`: WhatsApp number in international digits format
- `AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, `AI_BASE_URL`: optional server-side AI assistant configuration
- `GA4_MEASUREMENT_ID` or `PLAUSIBLE_DOMAIN`: optional analytics
- `STUDIO_DATA_DIR`: optional persistent data directory

The AI assistant remains safely unavailable until valid AI settings are configured; no API key is exposed to the browser. Booking requests are enquiries and are not date confirmations.

## Existing features retained

- Home, Portfolio, About, Journal and Contact pages
- Existing portfolio, journal, lightbox, enquiry and booking JavaScript
- FastAPI APIs, database, admin authentication, client galleries, booking planner data, package/project management and assistant service
- Existing backend test suite

The ZIP did not contain the original `images/` assets (the directory was empty). Existing externally hosted photography references remain in place. A lightweight local SVG 360 Studios mark is included to replace broken references to the absent `logo360.jpeg`; replace `frontend-static/images/logo360.svg` with the approved brand mark if available.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest -q
```
