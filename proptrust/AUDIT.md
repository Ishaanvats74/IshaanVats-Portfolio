# PropTrust API audit

## Phase 1 gate — passed

Baseline: 20 tests passed before changes. After repairs/extensions: **25 tests passed** (`python -m pytest -q --basetemp=.pytest-tmp-phase1`). `tests/test_phase1.py::test_full_phase1_demo` makes real ASGI HTTP requests against freshly seeded data for the requested buyer → admin → inspector → resident → publish → buyer → QC workflow. `test_api.py` covers existing approval, history, media, visibility, versioning and request cancellation. Seeds now contain 25 reviews (24 published, one privacy-held), including water-score contradiction and insufficient-data cases.

“Before” refers to the original P0 implementation. All implemented routes below were exercised by the HTTP tests; validation and role-denial checks cover original and newly added groups. Existing public read endpoints remain public for backward compatibility; buyers can also use them. Admin inherits inspector/buyer permissions as before. Draft mutation and resident aggregates are restricted to the owning inspector/admin. Review moderation requires a property assignment or admin.

| Endpoint | Before | Guard correct | Works E2E | Issue / fix |
| --- | --- | --- | --- | --- |
| GET /health | Yes | Public | Yes | Preserved |
| GET /meta | Yes | Public | Yes | Preserved sample flag |
| GET /rubric | Yes | Public | Yes | Exact seven existing factor keys |
| POST /auth/demo-login | Yes | Public, sample users only | Yes | Rate limited |
| GET /auth/me | Yes | Any authenticated role | Yes | Preserved JWT checks |
| GET /properties | Yes | Public/buyer; private stub filtering | Yes | Added `search` alias; preserved `q`, city, locality, sort and pagination |
| POST /properties | Yes | Authenticated; buyer allowed | Yes | Created unverified, creator/admin visibility |
| GET /properties/{id} | Yes | Visibility checked | Yes | Replaced unavailable resident placeholders with real aggregates/summary |
| GET /properties/{id}/history | Yes | Visibility checked | Yes | Published only, paginated |
| GET /properties/compare | Yes | Visibility checked | Yes | Published inspection data; separate resident ratings |
| GET /properties/{id}/reviews | No | Public visible property; assignment/admin moderation | Yes | Added published-only list, private fields excluded |
| POST /properties/{id}/inspection-requests | Yes | Buyer/admin | Yes | Preserved |
| POST /inspection-requests/{id}/cancel | Yes | Requesting buyer/admin | Yes | Pending/assigned only; prevents publication |
| GET /inspection-requests | Yes | Buyer own/admin all | Yes | Preserved backward compatibility |
| GET /users?role=inspector | Yes | Admin | Yes | Preserved dropdown |
| POST /inspection-requests/{id}/assign | Yes | Admin | Yes | Preserved notification and response |
| GET /inspector/assignments | Yes | Inspector/admin | Yes | Inspector own assignments |
| POST /inspections | Yes | Assigned inspector/admin | Yes | Idempotent by request |
| GET /inspections/{id} | Yes | Published public; draft owner/admin | Yes | Preserved |
| POST /inspections/{id}/resident-link | No | Owning inspector/admin | Yes | Random token, bounded expiry and capacity |
| PUT /inspections/{id} | Yes | Owning inspector/admin | Yes | Versioned; published corrections explicitly approved |
| POST /inspections/{id}/media | Yes | Owning inspector/admin, draft | Yes | Image verification, size limit, SHA-256 and capture date |
| GET /media/{id} | Yes | Published public; draft owner/admin | Yes | Preserved |
| GET /inspections/{id}/resident-aggregates | No | Owning inspector/admin | Yes | Code computes count/mean and rating themes |
| POST /inspections/{id}/ai-draft | Yes | Owning inspector/admin, draft | Yes | Existing structured mock/live Gemini path preserved |
| PUT /inspections/{id}/final | Yes | Owning inspector/admin, draft | Yes | AI review required, omitted observations removed |
| POST /inspections/{id}/publish | Yes | Owning inspector/admin | Yes | Approval/coverage/final checks; added background QC/summary |
| GET /resident/{token} | No | Public valid capability link | Yes | Closed/expired/full checks |
| POST /resident/{token}/reviews | No | Public valid capability link, rate limited | Yes | One device/link, bounded ratings/text; privacy holds without silently stripping input |
| POST /reviews/{id}/hide | No | Property inspector/admin | Yes | Recounts and regenerates summary |
| POST /properties/{id}/review-summary/regenerate | No | Admin, rate limited | Yes | Minimum three reviews; IDs validated, counts computed server-side |
| POST /properties/{id}/follow | No | Buyer/admin | Yes | Idempotent follow |
| DELETE /properties/{id}/follow | No | Buyer/admin | Yes | Idempotent removal |
| GET /follows | No | Buyer/admin | Yes | Added for followed-properties screen |
| GET /notifications | No | Authenticated, own only | Yes | Paginated |
| POST /notifications/{id}/read | No | Authenticated, own only | Yes | Ownership checked |
| POST /rank | No | Buyer/admin | Yes | Pure-code weighted scores, missing coverage, stable ties; optional AI explanation |
| POST /assistant/chat | No | Buyer/admin | Yes | Bounded tools, published only, citations, trace, advice refusal |
| POST /properties/{id}/nearby/refresh | No | Admin | Yes | Fixed Overpass endpoint, timeout, distances in code, cache fallback; sample stays offline |
| POST /admin/inspections/{id}/qc-run | No | Admin | Yes | Rule flags plus advisory schema-validated Gemini flags |
| GET /admin/qc-flags | No | Admin | Yes | Filtered/paginated |
| PATCH /admin/qc-flags/{id} | No | Admin | Yes | Required resolution note; no report edits |
| Spot-check endpoints | No | N/A | Not implemented | Audit-only P2 item; not trivial to add safely |
| Dispute endpoints | No | N/A | Not implemented | Audit-only P2 item; corrections already use versioned reports |

Publish checks verified: explicit approval, minimum coverage, visit context, final summary, AI-review gate, active assignment, code scores/tags/questions, public detail/history, completed request, follower notification, idempotent retry, background QC and summary. Original tests continue to pass.

Verification environment: Python 3.14, mock Gemini and the explicitly injected in-memory Motor-compatible test adapter. Live MongoDB Atlas, real Gemini credentials and external Overpass availability are separate deployment checks; no successful live-service verification is claimed. The existing single-worker P0 concurrency contract remains in effect. Review capacity/device operations are serialized by link in that worker, with a database unique index for device/link identity.

## Phase 2 gate — passed

**37 tests pass**, including all Phase 1 tests unchanged. `tests/test_research.py` verifies assignment → research → blind pre-brief → score submission → conflict → required-note resolution → publish → buyer three-track view. Additional checks cover Meko failure visibility/local fallback, scope isolation, source/content deduplication, stale sources, score caps, fractional-gap handling, ambiguous confirmation, failed/slow run acknowledgment, invalid evidence IDs/URLs, and unknown AI citation removal.

| Endpoint / behavior | Added / extended | Guard | Verification |
| --- | --- | --- | --- |
| POST /inspection-requests/{id}/assign | Extended, same base response | Admin | Creates run and queues bounded background research |
| GET /research-runs/{id} | Added | Assigned inspector/admin | Status, chronological trace, actual tokens and estimated savings |
| POST /research-runs/{id}/confirm-entity | Added | Assigned inspector/admin | Existing candidate only, resumes paused run |
| GET /research-runs/{id}/evidence | Added | Assigned inspector/admin | Verified default, all/rejected/unverified filter |
| GET /inspections/{id}/agent-brief | Added | Owning inspector/admin | Claims/URLs/dates only; scores/signals excluded |
| GET /inspections/{id}/reconciliation | Added | Owning inspector/admin | 403 until scores saved |
| PUT /inspections/{id}/reconciliation | Added | Owning inspector/admin | Required note, bounded confirmed score, audit version |
| PUT /inspections/{id} | Extended | Existing guard | Original inspector scores preserved; separate code reconciliation |
| POST /inspections/{id}/publish | Extended | Existing approval/owner guard | Research-complete/conflict gate; explicit failed-run acknowledgment lowers confidence |
| GET /properties/{id} | Extended | Existing visibility | Inspector, agent and final views; evidence URLs, resolution note and coverage |
| GET /rubric | Extended to 1.1 | Public | Existing fields unchanged; anchors/tracks/reconciliation added |
| GET /meta | Extended | Public | Active memory backend, Meko health and savings estimate |
| POST /inspections/{id}/ai-draft | Extended | Existing owner guard | Up to four photos; allowed inspector/resident/media/evidence refs; unknown refs dropped |
| Review summaries and QC | Extended | Existing guards | Three-source differences, persistent divergence and missing/rejected evidence checks |

Meko integration uses the real MCP transport and runtime-discovered input schemas rather than an invented REST endpoint. Sources: [official Meko MCP reference](https://docs.mekodata.ai/reference/mcp-server/), [official handoff example](https://github.com/YugabyteDB-Samples/meko-agent-handoff). The adapter mirrors evidence in MongoDB, never exports inspector scores, and allows only Critic-verified promotion. `memory_get_all` is a recent window rather than an export, so the complete property read uses the DB mirror. Meko account scopes do not partition properties; the adapter filters property scope independently. Remote IDs and credentialed calls require validation with the user's actual datapack/account; missing credentials deliberately produce local fallback. Mock runs report zero model tokens, not fabricated usage. Savings are explicitly estimates from reused source-text length.

Existing MongoDB remains the authoritative report store (the brief's SQL wording does not trigger a breaking database migration). Cached `.invalid` citations are conspicuously marked `isSample`; cached evidence is never attached to non-sample properties. Without live search credentials, live research records explicit gaps, not fabricated sources. AQI is regional modeled outdoor data and never mapped to a building factor; no property-specific flood provider is assumed. Publication gaps above 1, including fractional gaps below 2, conservatively require resolution.

## Phase 3 gate — passed

- Backend: **39 tests passed**, including original behavior, full Phase 1 HTTP flow, Phase 2 integration/edge cases, and AI-unavailable moderation/QC behavior.
- Frontend: **lint, TypeScript check and production build passed** on Next.js 16.4.3.
- Documented `npm run dev` startup also verified with a real HTTP 200 response from `/login`.
- Component tests: **8 passed** (accessible score ring, missing versus zero, four source labels, conflict/resolution states, approval/research/coverage gates).
- Playwright: **3 passed** using real offline API servers on dedicated ports, not frontend mocks. The first completes buyer request → admin assignment → inspector/resident link → resident feedback → inspector scores → AI review/final → approval/publish → buyer compare/rank/assistant → admin QC resolution. The second checks mobile property/resident layout overflow, arrow-key rating controls and seeded conflict resolution. The third checks desktop library, dark mode and keyboard skip navigation.
- Mobile property/report and resident-form screenshots, desktop light/dark screenshots and test reports were generated and visually inspected. Visible labels, focus and narrow layouts were checked; this is not a formal accessibility certification.

### Screen-to-API coverage

| Screen | API groups reachable |
| --- | --- |
| Login and shared shell | Demo login, auth/me, meta, notifications/read, role/theme state |
| Buyer property library | List/search/city/locality/sort, create unverified property |
| Property detail | Detail, history, review list, rubric-backed factors, inspection request, follow/unfollow, comparison link |
| Following & updates | Follows, own requests and cancellation, notifications/read |
| Compare / Your priorities / Ask PropTrust | Compare, rank/explanation, assistant/tool trace/citations |
| Admin inspection queue | Request list, inspector users, assign and research link |
| Research monitor | Run status/trace, evidence filters, entity confirmation |
| Inspector assignments/workspace | Assignments, create/get/edit inspection, resident-link, media upload/read, resident aggregates, brief, reconciliation/read/resolve, AI draft, final and publish |
| Public resident form | Capability form schema, review submission and specific link/device/error states |
| Admin QC / moderation / property utilities | QC run/list/filter/resolve, review hide, review-summary regenerate, nearby refresh |
| API reference link | Health and the full OpenAPI/rubric/reference surface |

The UI preserves the backend as the authority for scores, approvals, source validation and roles. Form labels use explicit control IDs. Role switches clear query caches so another role does not inherit private cached property results. Autosave serializes writes and reads the current version before editing; conflicts invalidate AI/final review. Browser tests refuse to reuse the user's already-running API/frontend, and their isolated build does not change the normal production API base URL.

Final operational limits: credentialed Meko/Gemini/Brave/Atlas and cloud deployment remain unverified; single worker/instance and local evidence storage remain MVP constraints. Spot checks/disputes are audited but not implemented, and Spaces/S3 remains deferred. The complete file inventory and run/demo guides are in `CHANGES.md`, `README.md` and `DEMO.md`.
