# PropTrust — property evidence, with accountability

PropTrust combines inspector observations, independent agent research and resident experiences. It is a working hackathon demo with a FastAPI backend and a separate Next.js/Tailwind frontend. Code computes scores. AI output remains a draft. An inspector must approve every publication.

This directory is independent of the existing portfolio application in the parent directory. The portfolio and its configuration were not replaced.

For a beginner-friendly, step-by-step explanation of each role and the frontend-to-backend flow, read **[Role workflows and internals](ROLE_WORKFLOWS_AND_INTERNALS.md)**.

## Start the complete app on Windows

Requirements: Python 3.11+, Node.js 20.9+ (Node 24 tested), and npm. The offline demo needs no MongoDB, Gemini, search or Meko credentials.

**Terminal 1 — backend**, from `proptrust`:

```powershell
# If you do not already have a virtual environment:
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.setup_local
python run.py --offline
```

If an earlier backend is running on port 8000, stop that terminal with Ctrl+C before restarting it with the updated code. Do not run `app/main.py` directly. Use the commands above from the `proptrust` directory.

**Terminal 2 — frontend**, from `proptrust`:

```powershell
cd frontend
npm install
# A .env.local has already been prepared in this checkout.
# For a fresh checkout, copy .env.example to .env.local if it does not exist.
npm run dev
```

Open **http://127.0.0.1:3001/login**. API reference: **http://127.0.0.1:8000/docs**. The frontend uses real HTTP API responses, including in the offline demo; it contains no mocked property dataset.

Offline mode explicitly selects mock Gemini, local shared memory, demo authentication and an in-memory database seeded at startup. All changes reset when the backend stops. Seeded properties, people, addresses, reviews, evidence and traces are fictional and marked as sample data. Reserved `.invalid` source URLs identify cached fixtures, not live citations. Real user-created properties never receive cached fictional web evidence.

On macOS/Linux activate with `source venv/bin/activate`; use the same Python module commands. The Playwright backend launcher also supports the platform's venv executable.

## Environment files — keys ready for your values

Backend: `proptrust/.env`, based on `.env.example`. A random JWT secret has been generated privately. `python -m scripts.setup_local` fills missing settings without overwriting configured credentials. Frontend: `frontend/.env.local`, based on `frontend/.env.example`. Both credential-bearing files are ignored by Git. Never put backend secrets in `NEXT_PUBLIC_*` variables.

| Variable | What to put here |
| --- | --- |
| `MONGODB_URI` | Atlas connection string, or `mongodb://localhost:27017` |
| `MONGODB_DB` | Database name, default `proptrust` |
| `JWT_SECRET` | Generated secret of at least 32 characters; keep it private |
| `DEMO_AUTH_ENABLED` | `true` only for the open demo role-login flow |
| `GEMINI_API_KEY` | Your Gemini API key for live calls |
| `GEMINI_MODEL` | An available model for your account; configurable default in the example |
| `GEMINI_MOCK` | `true` for deterministic offline output; `false` for live Gemini |
| `MEMORY_BACKEND` | `local` or `meko` |
| `MEKO_API_KEY` | Meko user API key from Settings → API Keys |
| `MEKO_DATAPACK_ID` | Meko datapack UUID; the promoting account needs owner/maintainer privileges |
| `MEKO_URL` | Default official MCP endpoint: `https://mcp.mekodata.ai/mcp` |
| `MEKO_TIMEOUT_SECONDS` | Per-operation Meko timeout, default 10 |
| `DEMO_CACHED_RUN` | `true` to replay labeled research fixtures for sample properties only |
| `RESEARCH_TIMEOUT_SECONDS` | Maximum time for each research execution, default 120 |
| `RESEARCH_MAX_EXTRA_ROUNDS` | Gap-research retries, from 0 to 2 |
| `WEB_SEARCH_API_KEY` | Brave Search subscription token for live public-web search |
| `CORS_ORIGINS` | JSON array of frontend origins; localhost/127.0.0.1 ports 3000/3001 are included |
| `DEVICE_HASH_SECRET` | Optional separate HMAC secret for review-device hashes; otherwise JWT secret is used |
| `MIN_FACTORS_SCORED` | Publication minimum, default 4 of the seven factors |
| `MIN_REVIEWS_FOR_SUMMARY` | Minimum published reviews, default 3 |
| `PUBLIC_RATE_LIMIT` | Default `120/minute`, per IP/process |
| `AI_RATE_LIMIT` | Default `10/minute`, also used for demo login |
| `RESIDENT_RATE_LIMIT` | Default `5/minute`, per IP/process for review submissions |
| `STORAGE_BACKEND` | `local` in this version |
| `UPLOAD_DIR` | Local evidence directory, default `./uploads` |
| `MAX_UPLOAD_BYTES` | Maximum image bytes, default 5 MiB |
| `MAX_REQUEST_BYTES` | Request limit including multipart overhead, default 6 MiB |
| `GEMINI_TIMEOUT_SECONDS`, `EXTERNAL_TIMEOUT_SECONDS` | Bounded external-call timeouts |
| `SPACES_*` | Reserved placeholders; S3/Spaces remains a known gap |
| `NEXT_PUBLIC_API_BASE_URL` | In `frontend/.env.local`: default `http://127.0.0.1:8000`; rebuild after changing for production |

Do not leave `JWT_SECRET` empty. The local launcher creates or fills it but deployment intentionally requires valid configuration. Settings load `proptrust/.env` regardless of the shell's current directory.

## Persistent MongoDB and live AI

1. Start a local MongoDB (`docker compose up -d mongo` with Docker Desktop running), or configure Atlas network access and `MONGODB_URI`.
2. Set your environment values. Start with `GEMINI_MOCK=true` and `MEMORY_BACKEND=local` while validating database connectivity.
3. From `proptrust`, run `python -m scripts.seed`, then `python run.py`.
4. For live services, set `GEMINI_MOCK=false`, add `GEMINI_API_KEY`, `WEB_SEARCH_API_KEY`, and optional Meko credentials; restart the backend.
5. For direct ASGI deployment: `python -m uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000 --workers 1`.

The seed recreates sample records only and preserves non-sample records. Stop application writes while reseeding. It creates 5 users, 6 properties in two fictional localities, 12 published inspections across different visit contexts, a pending request, an assigned request and draft, 25 reviews, sample media/nearby data, a completed cached research run and an unresolved water-supply conflict in `sample-draft`.

Demo users: `sample-buyer-1`, `sample-buyer-2`, `sample-admin`, `sample-inspector-1` (Cedar Demo), `sample-inspector-2` (Maple Demo, seeded conflict). Login is intentionally open by user ID in demo mode. This is not production identity verification.

## What the app includes

- Buyer library with search/city/locality/sort, private unverified-property creation, requests/cancellation, reports, seasonal history, comparison, follows and notifications.
- Resident capability links, mobile/keyboard-friendly ratings, device/link limits, privacy moderation and server-grounded summaries.
- Inspector assignments, independent pre-brief, resident QR/link creation, serial version-aware autosave, rubric anchors, source labels, uploads, resident aggregates, reconciliation, AI draft review and explicit approval.
- Admin assignment queue, inspector dropdown, research status/trace/evidence/entity confirmation, QC filtering/resolution, review moderation, summary regeneration and nearby refresh.
- Personalized code-computed ranking, optional AI explanation, and a published-data-only buyer assistant with citations and a visible native Gemini tool trace.
- Light/dark themes, system default, reduced-motion support, skip navigation, visible focus, explicit form labels, responsive tables and designed loading/empty/error states.

The exact factor keys stay unchanged: `water_supply`, `power_backup`, `cleanliness`, `drainage_waterlogging`, `noise`, `security`, `amenities_commute`. GET `/rubric` is backward-compatible version 1.1, with inspector and agent tracks, source requirements and reconciliation rules.

## Research, Meko and scoring

Assignment creates a property-scoped research run. Orchestrator plans independent factor work, EntityResolver checks identity, Researchers search shared memory before public sources, and Critic checks quotations/entity/recency before promotion. Researchers run in bounded parallel tasks; there are at most two extra gap rounds. Trace entries show tools, results, memory hits and timestamps. Real model token usage is recorded; mock calls use zero. Savings are labeled estimates based on reused source-text length.

The Meko adapter uses the real MCP client and runtime-discovered tool schemas. It calls documented memory/conversation/token tools; it does not invent a REST API. The local mirror is authoritative for property scope and trust checks, because Meko agent labels are not a property isolation boundary and `memory_get_all` returns only a recent window. The adapter falls back locally on failure, logs the operation without credentials, and exposes `memoryBackend`, `mekoHealthy` and `tokensSaved` in `/meta`. A failed remote operation trips local fallback for the remainder of that run. Only Critic-verified evidence can be promoted. Inspector scores/notes never enter the agent memory interface.

References: [Meko MCP reference](https://docs.mekodata.ai/reference/mcp-server/), [Yugabyte's handoff example](https://github.com/YugabyteDB-Samples/meko-agent-handoff), [official Gemini SDK](https://googleapis.github.io/python-genai/).

Agent scoring requires at least two distinct verified sources with nonduplicate content. Code maps extracted signals to anchors 1–4, conservatively taking the lowest supported anchor; no agent score can be 0 or 5. Source count, diversity and known publication recency determine confidence. Sources older than 24 months are excluded from agent scoring; re-inspection researches missing or older-than-12-month evidence. Unknown publication dates cannot supply high recency confidence.

Code reconciles each factor. Gaps up to 1 use the weighted inspector/agent mean (inspector weight 0.5–0.75, default 0.6); larger gaps require a human note and confirmed final score. Fractional gaps between 1 and 2 conservatively require resolution. Inspector-only and web-only factors remain visibly distinct; unassessed factors remain missing. Resident averages affect confidence and QC but never enter the final score. Original inspector scores remain unchanged. Overall scores, ranking and tags use the final reconciled factors.

The agent brief shows verified claims/links without scores or extracted sentiment signals. Reconciliation returns 403 before scores are saved. Publication requires no unresolved conflict and completed research; failed/timed-out research requires explicit unavailable-evidence acknowledgment and low confidence. Active runs interrupted by a restart become failed with partial evidence retained. Published reports retain their evidence snapshot; a later research read cannot silently replace their scores.

AI drafts include inspector inputs, up to four photos, verified claims, resident aggregates and reconciliation. The server drops observations with unknown source references and rejects unsupported photo references. Unchecked observations are removed at final review. Manual entry remains available. Prompts delimit untrusted data, require provided-data grounding and decline legal/financial/medical advice. Every structured call is Pydantic-validated, with one parse-repair attempt and a clear manual-entry fallback. Dates and review counts in assistant citations are canonicalized from the database.

## Verification

Backend, from `proptrust`:

```powershell
python -m pytest -q --basetemp=.pytest-tmp
python -m scripts.smoke
```

Frontend, from `proptrust/frontend`:

```powershell
npm run lint
npm run typecheck
npm run test
npm run build
npx playwright install chromium
npm run test:e2e
```

The Playwright suite starts its own offline backend on **18000** and isolated frontend build on **13001**, leaving your running port-8000/3001 apps alone. It refuses to reuse unknown servers, cleans up its own processes, and uses an independent `.next-e2e` build. No frontend API mocks are used. Results and screenshots are written to ignored `frontend/test-results` and `frontend/playwright-report`. The component suite checks source chips, score accessibility, conflict states and publication gating. Browser checks cover the four roles, seeded conflict resolution, mobile overflow and keyboard rating controls. See `AUDIT.md` for phase gates and `CHANGES.md` for files by phase.

## Demo click path

See **[DEMO.md](DEMO.md)** for the exact path, including the seed conflict and credential-free research replay. Use separate browser profiles/incognito windows for simultaneous roles, or “Switch demo role” in the account menu. Sessions are per browser tab. Role changes clear cached private data.

## Deployment and limits

Backend Dockerfile: set the source directory to `proptrust`, provide encrypted environment variables, use Atlas, and run one instance/worker. `PORT` defaults to 8080 in the image. Seed separately from a trusted console. Frontend: `npm run build` then `npm run start` on port 3001; configure `NEXT_PUBLIC_API_BASE_URL` before build and include its origin in backend CORS.

Known gaps and assumptions:

- Live Meko/datapack grants, Gemini model availability, Brave Search, Atlas and deployment are not credential-tested here. The documented adapter signatures and local failure behavior are tested; validate real remote response IDs and access grants with your account.
- Existing MongoDB remains the authoritative score/report store. The request's SQL wording was not interpreted as authorization for a breaking database migration.
- Background research and publish tasks run in the API process. Use one worker/instance for this MVP; durable queues, multi-instance locking and transactional outbox recovery are future work. Publish retries repair idempotent cross-collection side effects.
- Local uploads are ephemeral on DigitalOcean App Platform. S3/Spaces, spot checks and disputes remain unimplemented (spot checks/disputes were audit-only in this request). Do not rely on local evidence surviving redeployment.
- Missing search credentials or available sources produce explicit `not_found` evidence and null agent scores. Public-source fetching checks HTTPS/public addresses and robots policy, does not follow redirects automatically, and fetches only search-discovered URLs. Site-specific terms must be reviewed for any source/provider you enable in deployment.
- Open-Meteo is available as regional modeled outdoor-air context; it does not establish indoor conditions. A property-specific flood provider is not assumed. No flood-risk or legal-status guarantee is inferred.
- Automated mobile/keyboard checks and visual review are included; no formal WCAG certification is claimed.
