# AsistanBro

A privacy-first, cost-optimized AI coding assistant for VS Code. AsistanBro operates strictly through your own local backend (BYOK — Bring Your Own Key). No AsistanBro cloud — your code stays on your machine and goes only to the LLM providers you configure.

**Supported providers:** Groq, Gemini, OpenRouter

---

## Quick start (about 2 minutes)

AsistanBro needs a lightweight local backend for routing, semantic caching, and cost tracking.

### 1. Start the local backend

```bash
git clone https://github.com/suleymanngulter/asistanbro.git
cd asistanbro
cp .env.example .env
# Add your LLM keys (Groq, Gemini, OpenRouter) to .env
docker compose up -d --build
```

The backend listens at `http://localhost:8000`.

### 2. Configure the extension

Link the extension to your local backend:

1. **Get the backend API key**
   - Either set `ASISTANBRO_API_KEY=your_key` in `.env` before starting, **or**
   - Let the backend generate one and read it: `cat backend/data/.api_key`
2. In VS Code, open the Command Palette (`Ctrl+Shift+P` / `Cmd+Shift+P`) and run **AsistanBro: Set API Key**. Paste the key (stored in SecretStorage, not in settings).
3. (Optional) If you changed the backend host/port, set `asistanbro.backendUrl` in VS Code Settings (default: `http://localhost:8000`).

### 3. Ask a question

Use the Command Palette or right-click selected code in the editor and choose **Ask a Question**. The answer opens in a webview panel.

---

## Commands

| Command | Description |
|---------|-------------|
| **Ask a Question** | Send a prompt (and optional selection) to the local backend |
| **AsistanBro: Set API Key** | Store the backend API key in SecretStorage |
| **AsistanBro: Clear API Key** | Remove the stored key |

## Settings

| Setting | Default | Description |
|---------|---------|-------------|
| `asistanbro.backendUrl` | `http://localhost:8000` | Local (or remote) backend base URL |
| `asistanbro.defaultProvider` | `groq` | Default LLM provider |
| `asistanbro.defaultModel` | `llama-3.3-70b-versatile` | Default model |

## Why local-first?

- **Privacy** — no AsistanBro-hosted proxy; traffic goes from your machine to the providers you choose
- **Cost** — semantic cache avoids paying twice for similar questions
- **BYOK** — no subscription; you pay only for LLM usage

## Development

```bash
cd frontend
npm install
npm run compile
# F5 → Extension Development Host
```

See the [repository README](https://github.com/suleymanngulter/asistanbro) for backend details, ADRs, and deployment notes.
