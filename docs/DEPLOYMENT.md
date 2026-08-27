# Deployment Runbook

## 1. Pre-deploy checklist

- [ ] `backend/.env.example` reviewed and production secrets prepared
- [ ] Backend tests pass: `pytest tests/`
- [ ] Frontend quality gate passes: `npm run compile && npm run lint && npm test`
- [ ] Extension package build passes: `npm run package`
- [ ] Release version updated in `frontend/package.json`
- [ ] Changelog updated

## 2. Stage deployment

1. Deploy backend with stage env vars:
   - `GROQ_API_KEY` and/or `GEMINI_API_KEY`
   - `ASISTANBRO_PROVIDER`
   - `ASISTANBRO_MODEL`
   - `ASISTANBRO_CACHE_PATH`
2. Point extension setting `asistanbro.backendUrl` to stage URL.
3. Run smoke tests:
   - `GET /health`
   - `GET /config`
   - `GET /agents`
   - `POST /ask`

## 3. Production rollout

1. Tag release (`vX.Y.Z`) to trigger release workflow.
2. Promote backend artifact/image from stage to production.
3. Update extension backend URL for production consumers.
4. Execute the same smoke tests on production.

## 3.1 Extension Marketplace publish

1. Create a Visual Studio Marketplace publisher.
2. Create an Azure DevOps PAT with Marketplace publish permission.
3. Add PAT to GitHub Secrets as `VSCE_PAT`.
4. Trigger release by:
   - pushing a `v*` tag, or
   - creating a GitHub Release with `published` event.
5. Workflow performs:
   - `npm ci`
   - `npm run compile`
   - `npm run lint`
   - `npm test`
   - `npx @vscode/vsce package`
   - `npx @vscode/vsce publish -p ${{ secrets.VSCE_PAT }}`

## 4. Monitoring (first 24 hours)

- Error rate for `/ask` and `/agents/*/execute`
- P95 latency for `/ask`
- Provider authentication failures (401/403 upstream)
- Cache hit ratio trend

## 5. Rollback plan

1. Re-deploy previous backend artifact/image.
2. Restore previous extension version in release notes and distribution channel.
3. Re-run smoke tests on rolled-back environment.
4. Keep incident notes: start time, impact scope, root cause, mitigation.

## 6. Post-release checklist (VS Code extension)

- Marketplace page shows expected version, icon, and metadata.
- Changelog and release notes are visible.
- Extension installs correctly from Marketplace.
- Settings UI includes:
  - `asistanbro.backendUrl`
  - `asistanbro.defaultProvider`
  - `asistanbro.defaultModel`
- Command palette action `AsistanBro: Ask a Question` executes without errors.
