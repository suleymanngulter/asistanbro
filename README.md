# AsistanBro

Privacy-first, **local-backend** AI coding assistant for VS Code (BYOK).  
No AsistanBro cloud — your code stays on your machine and only goes to the LLM providers **you** configure (**Groq**, **Gemini**, **OpenRouter**).

This repository is a **monorepo**: FastAPI backend + VS Code extension.

| Install | Link |
|---------|------|
| VS Code Marketplace | *[Coming soon]* — `https://marketplace.visualstudio.com/items?itemName=asistanbroapp.asistanbro` |
| Source | [github.com/suleymanngulter/asistanbro](https://github.com/suleymanngulter/asistanbro) |

Marketplace-facing install copy also lives in [`frontend/README.md`](frontend/README.md) (packaged with the extension).

---

## Quick start (end users)

### 1. Run the local backend (Docker)

```bash
git clone https://github.com/suleymanngulter/asistanbro.git
cd asistanbro
cp .env.example .env
# Add at least one LLM key: GROQ_API_KEY / GEMINI_API_KEY / OPENROUTER_API_KEY
docker compose up -d --build
```

- API: `http://localhost:8000`
- Health (no auth): `http://localhost:8000/health`
- Data: `backend/data/` → `usage.sqlite`, `.api_key`, Chroma `semantic_cache/`

Stop without deleting data: `docker compose down`

### 2. Connect the VS Code extension

1. **Backend API key** (not your Groq/Gemini key):
   - Set `ASISTANBRO_API_KEY=your_key` in `.env` before start, **or**
   - Let the backend generate one: `cat backend/data/.api_key`
2. Install the extension (Marketplace when available, or load from `frontend/` in development).
3. Command Palette → **AsistanBro: Set API Key** → paste the backend key (SecretStorage — never put it in `settings.json`).
4. Optional: set `asistanbro.backendUrl` if not using `http://localhost:8000`.

### 3. Ask a question

Command Palette or editor context menu → **Ask a Question**. Answers open in a webview panel (cache hits marked clearly).

---

## Features

- Semantic cache (ChromaDB) — similar questions can cost **$0**
- Multi-provider + failover when the primary circuit opens
- Usage / cost tracking (SQLite)
- API-key auth + per-key rate limit

---

## Repository layout

```
asistanbro/
├── backend/                 # FastAPI app (app/ package)
│   ├── app/                 # routers, providers, services, resilience
│   ├── data/                # runtime only (gitignored secrets/db/cache)
│   └── tests/
├── frontend/                # VS Code extension (Marketplace package)
├── docs/architecture/adr/   # Architecture Decision Records
├── docker-compose.yml       # one-command local backend
└── .env.example
```

---

## Contributing (developers)

### Backend without Docker

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # or use repo-root .env with compose
uvicorn app.main:app --reload
pytest tests/
```

Requirements: Python **3.12+**. On Linux, Chroma/native builds may need `python3.12-devel`, `gcc-c++`, `make`. ~32 GB RAM is comfortable for embeddings (less can work).

### Extension (F5)

```bash
cd frontend
npm install
npm run compile
```

1. Open the **`frontend/`** folder in VS Code (or the monorepo root with the correct launch config).
2. Press **F5** → Extension Development Host.
3. With the backend running and API key set, run **Ask a Question**.

Useful scripts: `npm run lint`, `npm test`, `npm run package` (VSIX).

### Adding an LLM provider

1. Subclass `backend/app/providers/base_provider.py`
2. Implement `generate_response`, `get_models`, `validate_config`
3. Register in `backend/app/providers/provider_factory.py`

### Docs & CI

- ADRs: [`docs/architecture/adr/`](docs/architecture/adr/)
- Testing: [`docs/TESTING.md`](docs/TESTING.md)
- Deploy / Marketplace publish: [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
- Workflows: `backend-ci.yml`, `frontend-ci.yml`, `release.yml` (publishes when `VSCE_PAT` is set)

Workflow: fork → branch → PR.

---

## Configuration & secrets

| What | Where |
|------|--------|
| LLM keys | `.env` / `backend/.env` (`GROQ_*`, `GEMINI_*`, `OPENROUTER_*`) |
| Backend↔extension auth | `ASISTANBRO_API_KEY` or generated `backend/data/.api_key` |
| Extension API key | VS Code **SecretStorage** via **Set API Key** |
| App defaults | `backend/app/config/default.json` |
| Extension settings | `asistanbro.backendUrl`, `defaultProvider`, `defaultModel` |

Never commit real API keys.

### Cache migration note

After scoped-cache changes, wipe old Chroma data once if needed:

```bash
rm -rf backend/data/semantic_cache
```

---

## API smoke checks

```bash
curl http://localhost:8000/health
curl -H "X-API-Key: YOUR_KEY" http://localhost:8000/config
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_KEY" \
  -d '{"prompt":"How does list comprehension work in Python?","project_context":""}'
```

Interactive docs: `http://localhost:8000/docs`

---

## License

MIT — issues welcome on GitHub.
