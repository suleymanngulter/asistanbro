# Testing Guide

## Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pytest tests/
```

### Backend test groups
- Unit-style tests:
  - `tests/test_cache_service.py`
  - `tests/test_providers.py`
  - `tests/test_agent_service.py`
- API smoke tests:
  - `tests/test_smoke_api.py`
  - `tests/test_main.py`
  - `tests/test_agents_router.py`

## Frontend

```bash
cd frontend
npm ci
npm run compile
npm run lint
npm test
```

## Manual E2E checklist

1. Start backend: `uvicorn app.main:app --host 127.0.0.1 --port 8000`
2. Confirm APIs:
   - `GET /health`
   - `GET /config`
   - `GET /agents`
3. In `frontend`, run `npm run compile`
4. Press `F5` in VS Code to open Extension Development Host
5. Select code in editor and run `AsistanBro: Ask a Question`
6. Verify webview render and `Copy Response` action
