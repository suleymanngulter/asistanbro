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

## agy provider (Antigravity CLI)

The `agy` provider delegates prompts to the local Antigravity CLI (`agy`) instead of calling a metered HTTP API.

- **Host-only**: requires the backend to run directly on the host (not inside Docker) after completing `agy login`.
- **Text only**: invokes `agy --mode plan` with an empty permission allow-list inside an empty workspace directory (not your project), so it is meant to answer in text, not to edit files.
- **Resilience**: runs with no automatic retries (`retryable = False`) and uses `AGY_TIMEOUT_SECONDS` (default `300`) as its execution timeout.
- **Environment variables**:
  - `AGY_BIN` — path to the `agy` executable (default `~/.gemini/bin/agy`)
  - `AGY_WORKSPACE` — isolated working directory (default `backend/data/agy-workspace`)
  - `AGY_TIMEOUT_SECONDS` — per-call timeout in seconds (default `300`)

Example agent configuration and routing fallback in `app/config/default.json`:

```json
{
  "agents": {
    "reviewer": {
      "provider": "agy",
      "model": "gemini-4-hydrogen-medium",
      "system_message": "You are a code review expert.",
      "temperature": 0.4,
      "max_tokens": 2048
    }
  },
  "routing": {
    "primary": {
      "provider": "agy",
      "model": "gemini-4-hydrogen-medium"
    },
    "fallback": {
      "provider": "gemini",
      "model": "gemini-1.5-flash"
    }
  }
}
```

## Package layout

- `app/api/routers` — HTTP endpoints
- `app/api/schemas` — Pydantic DTOs
- `app/api/deps.py` — shared Cache / Usage / Agent services
- `app/providers`, `app/services`, `app/resilience`, `app/middleware`

## Tests

```bash
pytest tests/
```
