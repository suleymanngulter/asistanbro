# AsistanBro Backend

FastAPI backend using the `app/` package layout.

## Setup

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
# from backend/
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# or factory:
uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000
```

## Environment

Create `backend/.env` (loaded by `app/config/settings.py`):

```env
GROQ_API_KEY=your_groq_api_key
GEMINI_API_KEY=your_gemini_api_key
ASISTANBRO_API_KEY=optional-shared-key
```

## Configuration

Edit `app/config/default.json` or override with env vars (`ASISTANBRO_PROVIDER`, `ASISTANBRO_MODEL`, `ASISTANBRO_CACHE_PATH`, …).

Runtime data lives under `backend/data/` (`.api_key`, `usage.sqlite`, Chroma `semantic_cache/`).

## Package layout

- `app/api/routers` — HTTP endpoints
- `app/api/schemas` — Pydantic DTOs
- `app/api/deps.py` — shared Cache / Usage / Agent services
- `app/providers`, `app/services`, `app/resilience`, `app/middleware`

## Tests

```bash
pytest tests/
```
