# Files changed by phase

All paths below are relative to `proptrust`. Existing portfolio files outside this directory were left as found; their pre-existing uncommitted changes were not included in this work. Generated environments, uploads, caches, dependencies and test artifacts are ignored.

## Phase 1 — API audit and gaps

New files:

- `AUDIT.md` — endpoint-by-endpoint baseline, guards, validation, fixes and test evidence.
- `app/models/community.py` — resident links/reviews, rank, chat and QC request validation.
- `app/routers/community.py` — capability links, review integrity/moderation, aggregates, follows and notifications.
- `app/routers/intelligence.py` — ranking, assistant, nearby refresh and admin QC.
- `app/services/reviews.py`, `summaries.py`, `ranking.py`, `nearby.py`, `qc_rules.py`, `qc.py` — deterministic calculations, grounding, cached external data and advisory quality checks.
- `app/ai/tools.py`, `assistant.py` — allowlisted published-data tools, bounded native Gemini calls, citations and trace.
- `tests/test_phase1.py` — full multi-role HTTP demonstration, integrity limits, roles, summary grounding and ranking.

Extended files:

- `app/config.py` — review, timeout, nearby, QC and rate thresholds.
- `app/db.py` — collection indexes and integrity constraints.
- `app/main.py` — router registration and metadata.
- `app/routers/properties.py` — `search` alias and real resident/summary fields.
- `app/routers/inspections.py` — background publish QC/summary tasks.
- `app/ai/schemas.py`, `mock.py`, `gemini_client.py`, `prompts.py` — structured schemas, deterministic mock variants and grounded prompts.
- `scripts/seed.py` — 25 reviews, privacy hold, contradiction, summary and QC sample data.

## Phase 2 — research, shared memory and reconciliation

New files:

- `app/research/__init__.py`, `models.py`, `memory.py`, `web_tools.py`, `agents.py`, `service.py`, `reconciliation.py`, `seed.py` — MCP/local memory, public-source tools, agent runtime, code scoring, conflicts and cached fixtures.
- `app/routers/research.py` — authorized run/evidence/entity/brief/reconciliation endpoints.
- `app/ai/usage.py` — per-call research usage callback.
- `tests/test_research.py` — scope/fallback, scoring/caps, blind reveal, conflict resolution, publication gates, ambiguity/timeout and invalid source references.

Extended files:

- `app/models/api.py` — additive research/report fields while preserving existing response members.
- `app/config.py`, `app/db.py`, `app/main.py` — research settings, indexes, metadata and interrupted-run recovery.
- `app/routers/requests.py` — asynchronous run creation on assignment and authorized property context.
- `app/routers/inspections.py` — score-save reconciliation, source-grounded multimodal drafts and safe published corrections.
- `app/routers/properties.py` — three-track factor views, confidence and coverage.
- `app/services/inspections.py`, `scoring.py`, `ranking.py`, `summaries.py`, `qc.py` — final-score publication, rubric 1.1, reconciled ranking, three-source comparison and divergence/missing-evidence rules.
- `app/ai/schemas.py`, `mock.py`, `gemini_client.py`, `assistant.py` — citation fields, mock agents, token usage, images and canonical citation dates/counts.
- `scripts/seed.py`, `run.py` — completed sample run/conflict and guaranteed local memory in offline mode.
- `requirements.txt` — official MCP client, HTML extraction and runtime tool-schema validation.
- `.env.example`, `scripts/setup_local.py` — credential placeholders, safe missing-key upgrade and frontend CORS origins.
- `AUDIT.md` — Phase 2 gate and endpoint matrix.

## Phase 3 — Next.js frontend, checks and guides

New frontend configuration:

- `frontend/package.json`, `package-lock.json`, `tsconfig.json`, `next-env.d.ts`, `next.config.ts`, `postcss.config.mjs`, `eslint.config.mjs`, `.gitignore`, `.env.example`, generated `AGENTS.md`.
- `frontend/vitest.config.ts`, `tests/setup.ts`, `tests/components.test.tsx`.
- `frontend/playwright.config.ts`, `e2e/demo.spec.ts`, `scripts/start-e2e.mjs` — isolated real-API browser tests, dedicated ports/build, desktop/light/dark/mobile screenshots.

New frontend application files:

- `frontend/src/lib/types.ts`, `api.ts` — real-response types, session token handling, consistent errors and source formatting.
- `frontend/src/components/providers.tsx`, `shell.tsx`, `ui.tsx` — Query caching, themes/toasts, role navigation, dialogs, source chips, cards, rings, trace, coverage and guards.
- `frontend/src/components/property-actions.tsx`, `property-card.tsx`, `history-chart.tsx`, `moderation.tsx`, `inspection-workspace.tsx` — request/create flows, history, review tools, serial autosave, evidence/QR, reconciliation and publication.
- `frontend/src/app/layout.tsx`, `globals.css`, `page.tsx`, `loading.tsx`, `error.tsx`, `not-found.tsx`.
- `frontend/src/app/login/page.tsx`.
- `frontend/src/app/properties/page.tsx`, `properties/[id]/page.tsx`.
- `frontend/src/app/compare/page.tsx`, `rank/page.tsx`, `assistant/page.tsx`, `following/page.tsx`.
- `frontend/src/app/admin/requests/page.tsx`, `admin/research/page.tsx`, `admin/qc/page.tsx`.
- `frontend/src/app/inspector/assignments/page.tsx`, `inspector/inspections/[id]/page.tsx`.
- `frontend/src/app/resident/[token]/page.tsx`.

Updated guides/support:

- `README.md` — complete backend/frontend setup, credential map, architecture, tests/deployment and limits.
- `DEMO.md` — exact four-role click path, seeded-conflict shortcut and automated replay.
- `AUDIT.md` — final checks and UI-to-endpoint mapping.
- `.dockerignore` — excludes frontend dependencies/builds from the backend image context.
- `.env` and `frontend/.env.local` — local configuration prepared without disclosing or overwriting configured credentials; these files are not tracked.

No production deployment, live-service credential validation, SQL migration, S3 implementation, spot-check flow or dispute flow is claimed.
