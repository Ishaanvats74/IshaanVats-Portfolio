# PropTrust: role-by-role workflows and how the app works

This guide explains how to use the current application and what happens behind each screen. Read the role workflows first. The second half connects those actions to frontend files, backend endpoints, services and stored records.

For installation and environment variables, see [README.md](README.md). For a compact presentation script, see [DEMO.md](DEMO.md). This guide is the slower, explanatory walkthrough.

## Contents

1. [Understand the whole journey](#understand-the-whole-journey)
2. [Start the app and choose a role](#start-the-app-and-choose-a-role)
3. [Buyer: step by step](#buyer-step-by-step)
4. [Administrator: step by step](#administrator-step-by-step)
5. [Inspector: step by step](#inspector-step-by-step)
6. [Resident: step by step](#resident-step-by-step)
7. [Who acts next?](#who-acts-next)
8. [Frontend and backend architecture](#frontend-and-backend-architecture)
9. [Which screen calls which endpoint?](#which-screen-calls-which-endpoint)
10. [What happens during assignment and research?](#what-happens-during-assignment-and-research)
11. [How scores and reconciliation work](#how-scores-and-reconciliation-work)
12. [What happens when a report is published?](#what-happens-when-a-report-is-published)
13. [Reviews, summaries, ranking and the assistant](#reviews-summaries-ranking-and-the-assistant)
14. [Where the data lives](#where-the-data-lives)
15. [Common questions and blocked steps](#common-questions-and-blocked-steps)
16. [Where to read the code](#where-to-read-the-code)

## Understand the whole journey

A buyer wants to understand a home. The administrator arranges an inspection. An inspector visits and records evidence. Residents contribute their experiences. A research team gathers a separate track of public information. Code compares the tracks, and the inspector resolves important disagreements before approving publication.

```mermaid
flowchart LR
    B[Buyer requests inspection] --> A[Admin assigns inspector]
    A --> R[Independent agent research]
    A --> I[Inspector visits and records evidence]
    I --> L[Inspector shares resident link]
    L --> V[Residents submit experiences]
    R --> C[Code reconciles evidence tracks]
    I --> C
    V --> C
    C --> H[Inspector resolves conflicts and reviews draft]
    H --> P[Inspector explicitly approves publication]
    P --> D[Buyer sees updated report and history]
    P --> Q[Admin reviews quality flags]
```

The resident input into reconciliation is a reference for confidence and QC. Its ratings are not automatically included in the inspector/agent weighted final-score formula.

| Role | Main responsibility | What that role produces |
| --- | --- | --- |
| Buyer | Ask for evidence and use published reports | Inspection requests, shortlist priorities, follows |
| Administrator | Coordinate work and review quality | Assignments, entity confirmations, QC decisions |
| Inspector | Establish conditions and approve the report | Recorded observations, evidence, conflict resolutions, final approval |
| Resident | Describe lived experience | Factor ratings and an optional comment |
| Research agents | Find and review public-source information | Evidence items, source links, trace and gaps |

The four agents are backend automation roles, not four more human login accounts. They cannot approve or publish an inspection.

## Start the app and choose a role

### 1. Start the backend

From `proptrust`, with its virtual environment active:

```powershell
python run.py --offline
```

The API runs at [http://127.0.0.1:8000](http://127.0.0.1:8000). Its interactive endpoint documentation is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Offline mode uses an in-memory database, mock Gemini and local shared memory. Sample data is loaded at startup. Your changes disappear when this backend stops. Restarting it gives you a fresh demo.

### 2. Start the frontend

In another terminal, from `proptrust/frontend`:

```powershell
npm run dev
```

Open [http://127.0.0.1:3001/login](http://127.0.0.1:3001/login).

### 3. Choose an account

| Login choice | Account used | What to use it for |
| --- | --- | --- |
| I’m a home buyer | `sample-buyer-1`, River Demo | Buyer workflow |
| I’m an administrator | `sample-admin`, Aster Demo | Assignment and quality-control workflow |
| I’m an inspector, with Cedar Demo selected | `sample-inspector-1` | A new inspection you assign to Cedar |
| I’m an inspector, with Maple Demo selected | `sample-inspector-2` | The existing sample draft with a water-supply conflict |
| Resident link | No account | Public resident feedback |

There is also a seeded `sample-buyer-2` account available through the demo-login API. The buyer role card currently selects buyer 1.

Use separate browser profiles for simultaneous roles, or choose **Switch demo role** from the account menu. Authentication is stored in the browser tab’s session storage. Switching roles clears frontend query caches.

The administrator can perform inspector/buyer actions at the API permission level. Its normal navigation emphasizes administration. Inspectors can edit only their own inspections; admin can access any inspection.

## Buyer: step by step

**Your goal:** obtain a useful report, understand its limits, and compare homes based on the factors that matter to you.

### 1. Browse the property library

1. Sign in using **I’m a home buyer**.
2. On **Discover properties**, search by property name, address or locality.
3. Use the city and locality filters, or change the sort order.
4. Open a property using its title or **Explore report**.

The score is out of 5. A missing score means the property has not been assessed, not that it scored zero. Coverage tells you how much evidence is available. A high score with limited coverage is different from a high score supported across all factors.

### 2. Read a property report

Read the report in this order:

1. Check the latest inspection date, season and time of day.
2. Look at confidence and coverage.
3. Read the final summary and its source chip.
4. Expand the factor cards to inspect evidence, source dates and Critic notes.
5. Compare the Inspector, Agents and Final columns.
6. Read resolution notes where the sources disagreed.
7. Review the visit-history chart. Change its selected factor to see different trends.
8. Read resident reviews and the resident summary as a separate perspective.
9. Use **Questions worth asking** when speaking to the seller.
10. Check nearby places, remembering that displayed distances are approximate straight-line distances.

Some older seeded published reports have no reconciled agent track. They can show **Inspector only** and **Limited confidence** even when an independent research run now exists for a new draft. The old report is not silently rewritten by that newer research.

### 3. Follow the property

1. Click **Follow property** on its detail page.
2. The button changes to **Following**.
3. When a new inspection is published, a notification is created for you.
4. Open it from the notification popover or **Following & updates**.

Following a property does not request a visit. It subscribes you to publication updates.

### 4. Request an inspection

1. Click **Request an inspection**.
2. Optionally enter a preferred visit date/time.
3. Click **Send request**.
4. The property page shows a pending request.

Your work now hands over to the administrator. You do not choose or assign an inspector yourself.

You can check progress under **Following & updates → Your inspection requests**. A request can be cancelled while pending or assigned. A completed request cannot be cancelled, and a cancelled request cannot publish.

### 5. Add a property that is missing

1. Go to **Discover properties → Add a property**.
2. Enter the name, address, locality, city and type.
3. Save it.
4. Open the new property and request an inspection.

It starts as **unverified**. The requester and admin can browse it; other buyers cannot. The assigned inspector gets its authorized request/workspace context. The property becomes publicly visible after an approved inspection is published.

### 6. Compare homes

1. Open **Compare** in the navigation, or click **Compare** on a report.
2. Select two different inspected properties.
3. Read the side-by-side scores and factor bars.
4. Check confidence, coverage and resident counts alongside the score differences.

This screen compares published data. It does not expose a working draft.

### 7. Rank your shortlist

1. Open **Your priorities**.
2. Select one or more inspected properties.
3. Set each priority slider from 0 to 5.
4. A weight of 0 excludes a factor; larger weights give it more importance.
5. Optionally keep the AI-explanation checkbox selected.
6. Click **Rank by my priorities**.
7. Open **Factor contributions** to see how the calculation was built.

This is your personalized ranking, not a change to the public inspection score. Code calculates the order. Gemini only explains that already-computed order when requested.

### 8. Ask the assistant

1. Open **Ask PropTrust**.
2. Optionally select properties to focus on.
3. Choose a suggested prompt or write a question.
4. Read the answer with its AI source chip.
5. Open citation chips to inspect the underlying report.
6. Expand **What I looked up** to see tool names, arguments and success/failure.

The assistant reads published information. It cannot assign inspectors, alter scores or publish reports. It declines legal, financial and medical advice.

**Buyer workflow complete:** you have a published evidence record, know its limitations, and can compare it with other homes. A later visit begins with another inspection request; it does not erase the earlier history.

## Administrator: step by step

**Your goal:** ensure that requests reach the right inspector, research identifies the right building, and quality issues receive a recorded decision.

### 1. Review incoming requests

1. Sign in using **I’m an administrator**.
2. Open **Inspection requests**.
3. Filter to pending requests if needed.
4. Review the property, requester and any preferred target date.

The queue includes all requests. A buyer’s queue includes only that buyer’s own requests.

### 2. Assign an inspector

1. Find the request you want to schedule.
2. Click **Assign inspector**.
3. Select Cedar Demo or Maple Demo from the inspector dropdown.
4. Enter a target visit date/time.
5. Click **Assign & start research**.

Two tracks now proceed: the human inspection assignment and independent agent research. The inspector receives an assignment notification. The API creates a research-run ID linked to the request.

Normal assignment is for a pending request. Repeating the same assignment to the same inspector is treated as an idempotent retry, not a second visit. Reassignment to a different inspector is not a supported queue operation in this version.

### 3. Monitor research

1. Click **View research** in the request row, or open **Research monitor**.
2. Select the run.
3. Read its status and agent timeline.
4. Inspect evidence using the verified, rejected, unverified or all-evidence filter.
5. Check source links, dates and Critic notes.
6. Inspect actual model tokens used and the separately labeled estimated savings.

The screen polls while a run is active. **Complete** means the bounded research attempt finished. It does not mean every factor found enough evidence. A completed run may still have explicit gaps and null agent scores.

### 4. Confirm an ambiguous building

If the run says **needs confirmation**:

1. Read the candidate names and addresses.
2. Open the map/source link.
3. Confirm the candidate that matches the intended building.
4. Click **Confirm building**.
5. Research resumes using that confirmation.

Do not choose a candidate simply to make a paused run disappear. If none is correct, leave it unresolved and correct the underlying request/property information through an appropriate follow-up. This UI currently offers selection of returned candidates, not a full address-correction workflow.

### 5. Review QC flags

1. Open **Quality control**.
2. Filter by status, severity or flag type.
3. Read a flag’s description, inspection ID and evidence references.
4. Open the linked property report where helpful.
5. Click **Review & resolve**.
6. Choose Actioned, Dismissed, or Keep open.
7. Enter a resolution note explaining your review and any follow-up.
8. Click **Save quality decision**.

To run checks manually, enter the inspection ID in **Run a quality check for an inspection**, then click **Run QC**.

A QC decision changes the flag record, not the report. For example, actioning a water-supply discrepancy does not automatically lower the water score. A corrected report requires a human-reviewed versioned correction or a new inspection. The current frontend primarily exposes the new-inspection route; published corrections are supported by the API.

### 6. Moderate reviews and refresh supporting data

For moderation:

1. Open **Quality control → Review moderation**.
2. Choose a property.
3. Inspect published, pending and hidden reviews.
4. Click **Hide** on a review that should not remain public.

For summary/nearby utilities:

1. Open the property from **Property library**.
2. Scroll to **Administrator utilities**.
3. Choose **Regenerate review summary** or **Refresh nearby places**.

The current moderation UI can hide reviews. It does not include an approve/unhide endpoint for promoting a pending privacy-held review. Do not expect a pending review to become public just because someone read it.

**Admin workflow complete:** an inspector is assigned, research is correctly scoped, and quality decisions are recorded with reasons. Publication still requires explicit inspector/admin approval of the inspection itself.

## Inspector: step by step

**Your goal:** record what the evidence supports, keep source tracks clear, resolve differences, and take responsibility for the published report.

### 1. Open your assignment

1. On login, select the inspector account you were assigned to.
2. Click **I’m an inspector**.
3. Open **My assignments**.
4. Check the property and target visit date.
5. Click **Open workspace**.

This creates a draft if none exists for the request. Clicking again reopens the same inspection rather than creating another draft.

For a ready-made conflict example, choose **Maple Demo · Inspector 2 · Seeded conflict** at login. The sample draft already contains visit context and scores, but remains unpublished.

### 2. Read the agent pre-brief

1. Start at **1 Agent pre-brief**.
2. Read the verified claims and their links.
3. Check dates, sample labels and Critic notes.
4. Treat them as things to verify on site.

The brief excludes computed agent scores and extracted signal fields. Research agents do not receive your inspector scores or notes through shared memory.

No verified claims is a valid result. It means you must rely on observations and explicitly acknowledge what public research could not establish.

### 3. Invite resident feedback

1. Click **Create resident link**.
2. Use **Copy link**, **Open resident form**, or **Download QR**.
3. Share that link/QR with residents.
4. Residents submit without creating an account.

The current workspace requests a seven-day link with a maximum of 50 responses. The backend supports other bounded expiry/capacity values through the API.

Your resident aggregates panel shows published-review counts, mean ratings and simple rule-based rating themes. Privacy-held and hidden reviews are excluded.

### 4. Record the visit and seven factors

1. Open **2 Inspector scores**.
2. Enter the visit date/time, time of day and season. All three context fields must be chosen before the form sends that context update.
3. Work through the seven factor cards.
4. Select the source: inspector observed, resident reported, or observed plus resident reported.
5. Choose a 0–5 score using the displayed rubric anchor.
6. Record the measured value, unit/context and notes.
7. Upload a supporting photo where useful.
8. Use the dash to leave a factor unassessed when evidence is missing.
9. Wait for **All changes saved** before moving on.

The same score direction applies to all factors: 5 is best. For noise, a high score means quieter conditions.

Scores and source changes save when selected. Text values/notes save on leaving the field. Writes are queued so each update uses the latest server version. If saving fails, the workspace displays the error; fix or repeat the edit before continuing.

**Resident prefilling is an explicit inspector action.** Clicking **Prefill resident ratings** copies the resident mean into an editable factor input and labels it resident-reported with a resident count. You must assess whether to keep that input. The system does not automatically blend the resident average into the independent inspector/agent reconciliation formula.

**Photo detail:** the backend stores image bytes, a SHA-256 hash and the submitted `takenAt`. The current frontend submits the upload-time timestamp; it does not extract the camera’s EXIF capture time or geotag. Do not interpret that timestamp as automatically verified camera metadata.

### 5. Submit and reveal the other track

1. Click **Submit scores & reveal agents**.
2. Read the confirmation dialog.
3. Click **Submit & reveal**.
4. Compare the separate source scores in **3 Reconciliation**.

Current implementation detail: saving at least one non-null factor sets `scoresSubmitted=true` on the backend. The button is a frontend confirmation/navigation step; there is no separate submit-scores endpoint. The reconciliation API is unlocked after scores are saved, not after a second dedicated submission request. The normal UI guides you through the confirmation step.

### 6. Resolve conflicting factors

For each card marked **Conflict · action needed**:

1. Read the inspector score, agent score, resident reference and source information.
2. Review what the visit actually established.
3. Enter a confirmed final score.
4. Write a resolution note explaining the evidence and your judgment.
5. Click **Resolve this factor**.
6. Continue only when no unresolved conflicts remain.

Example: the seeded water factor has inspector 5 versus agent 2. You might confirm 3 after establishing that the daily supply is limited, with a note explaining why. The original inspector 5 remains in its own column. The final 3 and your note are stored separately.

Resolving a conflict invalidates any earlier AI/final review. If you subsequently change the underlying inspector score or the agent score changes during draft research, the resolution may need to be made again.

### 7. Generate and review the AI draft, or write manually

1. Open **4 AI draft & final**.
2. Optionally click **Generate AI draft**.
3. Read the summary, observations, missing-data list and source references.
4. Check the observations you accept.
5. Leave unsupported observations unchecked; they are removed when final text is saved.
6. Photo claims carry **AI-observed, needs inspector confirmation**.
7. Check **I reviewed all AI observations** after completing the review.
8. Edit **Final summary** into the report you are willing to approve.
9. Optionally edit seller questions, one per line.
10. Click **Save final text & review**.

You can write a manual final summary without generating AI text. Once an AI draft exists, its review requirement must be completed. Generating a draft never changes your factor scores or publishes anything.

Leave seller questions untouched if you want the backend to generate them from low/missing final factor scores. Explicitly editing the field supplies your own list; an explicitly empty list is different from leaving it unspecified.

### 8. Approve and publish

1. Open **5 Review & publish**.
2. Verify visit context and the minimum scored-factor count (default four).
3. Confirm there are no unresolved source conflicts.
4. Confirm research is complete.
5. If research failed/timed out, read the limitation and explicitly acknowledge unavailable agent evidence. The report will have low confidence.
6. Verify the saved final summary and AI-review status.
7. Check **Inspector approval**.
8. Click **Approve & publish report**.
9. Confirm with **Publish report**.

Active or ambiguous research blocks publication. A failed run is different: it can use the explicit acknowledgment path. An unpublished draft, even one with a completed AI summary, is not visible as a public report.

### 9. Review the outcome and moderate if needed

1. After success, click **View published report**.
2. Check final scores, source columns, resolution notes and history.
3. Return to assignments for the next visit.
4. Use **Moderation** in the workspace to hide reviews for your assigned property when appropriate.

**Inspector workflow complete:** the report is published with explicit approval. The request is completed, followers are notified, and quality/summary background tasks have been queued. A later material change should be recorded through a new inspection or an authorized versioned correction.

## Resident: step by step

**Your goal:** share an honest lived experience without needing an account.

1. Open the link or scan the QR shared by the inspector.
2. Check that the form names the correct property.
3. Rate factors you can assess, from 1 to 5. Leave unknown factors unrated.
4. Optionally add a comment, years living there and comment language.
5. Avoid phone numbers, email addresses and personal names.
6. Click **Share my experience**.
7. Read the success or moderation message.

| What you see | What it means | What to do |
| --- | --- | --- |
| Experience received | Your submission was accepted | You are finished |
| Held for privacy review | A privacy pattern was detected; it is not public | Wait for the inspector/admin’s review process; do not keep resubmitting |
| Duplicate device | This device/link combination has already submitted | One response per device per link is allowed |
| Link expired/closed/full | The link can no longer accept feedback | Ask the inspector for a new link |
| Validation error | A required/bounded value is invalid | Correct the form and retry |

The device check is an HMAC hash of IP plus user-agent, not a verified personal identity. It is a demo integrity measure, not proof that every response comes from a unique person.

**Resident workflow complete:** the review is published or held pending. It does not modify inspector scores. Published reviews can update resident aggregates, summaries, confidence references and QC.

## Who acts next?

| Current situation | Next person/system | Next action |
| --- | --- | --- |
| Buyer submitted a request | Admin | Assign inspector and target date |
| Request assigned | Inspector and research automation | Visit/record evidence; research independently |
| Research needs entity confirmation | Assigned inspector or admin | Review candidates and confirm the right building |
| Resident link shared | Resident | Submit lived-experience ratings |
| Scores saved and sources conflict | Inspector | Confirm final score with a required note |
| Draft written but not approved | Inspector/admin | Review final text and explicitly approve publication |
| Report published | Buyer | Read it, compare/rank homes, ask grounded questions |
| QC flags created | Admin | Investigate and record a decision/follow-up |
| Conditions change later | Buyer/admin/inspector via a new request | Arrange another inspection; preserve old history |

## Frontend and backend architecture

The frontend is the screen you interact with. The backend decides whether an action is allowed, validates inputs, reads/writes data, computes scores and invokes external services.

```mermaid
flowchart TB
    UI[Next.js screens on port 3001] --> CLIENT[Typed API client and session token]
    CLIENT -->|HTTP JSON or multipart upload| API[FastAPI on port 8000]
    API --> GUARD[JWT, role and ownership checks]
    GUARD --> SERVICE[Python business services]
    SERVICE --> DB[(MongoDB collections)]
    SERVICE --> FILES[Local photo files]
    SERVICE --> AI[Gemini structured output and tool calls]
    SERVICE --> MEMORY[Meko MCP or local memory adapter]
    SERVICE --> SOURCES[Public search, map and open-data providers]
    DB --> SERVICE
    SERVICE -->|Response JSON| CLIENT
    CLIENT --> CACHE[React Query cache]
    CACHE --> UI
```

In offline mode, the database box is an in-memory Motor-compatible adapter, Gemini is deterministic mock output, and shared memory is local. The frontend still makes real HTTP requests to the backend.

### What happens after a click?

For example, **Send request**:

1. The frontend reads the form values.
2. `frontend/src/lib/api.ts` builds a request to the configured API base URL.
3. It adds `Authorization: Bearer <JWT>` for an authenticated operation.
4. FastAPI parses the JSON using its Pydantic model.
5. Auth dependencies validate the token, role and record visibility.
6. The route writes an `inspection_requests` document.
7. The backend returns the new request’s ID and status.
8. React Query invalidates relevant cached queries through the shared mutation helper (currently broad query invalidation).
9. The screen fetches updated data and shows the pending state/toast.

The browser does not directly access MongoDB, Meko, Gemini or the uploads folder. The backend holds credentials and permissions for those operations.

### Sessions, permissions and refresh behavior

- Login returns a JWT and a user record. The frontend keeps both in session storage.
- JWTs include the user ID, role, expiry, issuer and audience. The backend also checks the current stored user/role.
- `RoleGuard` changes what the UI displays, but backend checks are the actual authorization boundary.
- A 401 clears the local authenticated state and asks for sign-in. A 403 means the role/ownership does not allow that operation.
- React Query normally treats data as fresh for 15 seconds and retries failed reads once; individual screens can override this.
- Research status/evidence polls every three seconds while active. The admin queue and inspector assignments poll every five seconds; notifications poll every 15 seconds.
- Public published reports can be browsed without signing in. Private unverified-property and draft rules still apply.

## Which screen calls which endpoint?

`{propertyId}`, `{inspectionId}`, `{requestId}`, `{runId}` and `{token}` below are IDs returned by the backend. They are not interchangeable.

### Shared and buyer screens

| Screen/action | Backend request | What the response is used for |
| --- | --- | --- |
| Login role card | `POST /auth/demo-login` | JWT and selected user/role |
| Shared shell | `GET /auth/me`, `GET /meta` | Session check, sample banner and memory status |
| Notifications | `GET /notifications`, `POST /notifications/{id}/read` | Own updates/read status |
| Discover properties | `GET /properties` | Search/filter/sort/paginated cards; frontend also loads a property list for filter choices |
| Property cards | `GET /properties/{propertyId}` | Additional confidence/coverage information |
| Add property | `POST /properties` | New private unverified record |
| Property report | `GET /properties/{propertyId}` | Latest published report, factor views, resident aggregate and summary |
| Visit chart | `GET /properties/{propertyId}/history` | Published visits, sorted by visit date |
| Resident review list | `GET /properties/{propertyId}/reviews` | Published reviews only |
| Request visit | `POST /properties/{propertyId}/inspection-requests` | New pending request |
| Own request list | `GET /inspection-requests` | Buyer’s own requests; admin receives all |
| Cancel request | `POST /inspection-requests/{requestId}/cancel` | Cancels pending/assigned requests |
| Follow/unfollow | `POST` / `DELETE /properties/{propertyId}/follow` | Subscription state |
| Followed properties | `GET /follows` plus the property list | IDs used to build the watchlist |
| Compare | `GET /properties/compare?ids=a,b` | Separate published report payloads |
| Priority ranking | `POST /rank` | Computed order, contributions, coverage, optional AI explanation |
| Assistant | `POST /assistant/chat` | Answer, canonical citations and tool trace |

### Admin screens

| Screen/action | Backend request | What happens |
| --- | --- | --- |
| Inspection queue | `GET /inspection-requests` | All requests |
| Inspector dropdown | `GET /users?role=inspector` | Existing inspector IDs/names |
| Assign | `POST /inspection-requests/{requestId}/assign` | Assignment, notification, research-run creation and background start |
| Research monitor | `GET /research-runs/{runId}` | Status, trace, token usage, candidates and gaps |
| Evidence ledger | `GET /research-runs/{runId}/evidence?status=all` | Evidence items; omitting the filter defaults to verified |
| Confirm building | `POST /research-runs/{runId}/confirm-entity` | Records the selected candidate and resumes the run |
| QC list | `GET /admin/qc-flags` | Filtered quality flags |
| Run QC | `POST /admin/inspections/{inspectionId}/qc-run` | Deterministic rule checks and advisory Gemini contradiction checks |
| Resolve QC flag | `PATCH /admin/qc-flags/{id}` | Flag status, resolution note and reviewer |
| Regenerate summary | `POST /properties/{propertyId}/review-summary/regenerate` | Rebuilds summary from published reviews if enough exist |
| Refresh nearby | `POST /properties/{propertyId}/nearby/refresh` | Refreshes map context or returns cache/sample data |
| Moderation list | `GET /properties/{propertyId}/reviews?moderation=true` | Authorized inspector/admin can see non-public statuses |
| Hide review | `POST /reviews/{id}/hide` | Hides review, recounts and invalidates/regenerates summary |

### Inspector and resident screens

| Screen/action | Backend request | What happens |
| --- | --- | --- |
| My assignments | `GET /inspector/assignments` | Assigned requests belonging to the inspector |
| Open workspace | `POST /inspections` with `requestId` | Creates or reopens that request’s draft |
| Workspace load | `GET /inspections/{inspectionId}` | Draft fields, version and authorized property context |
| Inline scoring anchors | `GET /rubric` | Seven factors and inspector/agent rubric definitions |
| Independent pre-brief | `GET /inspections/{inspectionId}/agent-brief` | Verified claims/links without computed scores |
| Resident panel | `GET /inspections/{inspectionId}/resident-aggregates` | Counts, means and simple rating themes |
| Create link | `POST /inspections/{inspectionId}/resident-link` | Capability token, expiry and response limit |
| Autosave | `GET /inspections/{inspectionId}`, then `PUT /inspections/{inspectionId}` | Reads current version, merges changes, saves a new version |
| Upload | `POST /inspections/{inspectionId}/media` as multipart | Validates/stores image; returns media ID/hash |
| Attach uploaded evidence | `PUT /inspections/{inspectionId}` | Adds the returned media ID to its matching factor |
| Photo preview/download | `GET /media/{id}` | Checks draft/public permissions and serves image bytes |
| Reveal reconciliation | `GET /inspections/{inspectionId}/reconciliation` | Returns scores/conflicts after scores are saved |
| Resolve factor | `PUT /inspections/{inspectionId}/reconciliation` | Saves confirmed final score and required note |
| Generate draft | `POST /inspections/{inspectionId}/ai-draft` | Grounded, schema-validated AI draft |
| Save final | `PUT /inspections/{inspectionId}/final` | Final text, questions, accepted observation IDs and review acknowledgment |
| Publish | `POST /inspections/{inspectionId}/publish` | Full backend publication gate and side effects |
| Resident opens link | `GET /resident/{token}` | Property title and rating form schema after link checks |
| Resident submits | `POST /resident/{token}/reviews` | Validated review, privacy flags and published/pending status |

The QR image is generated in the browser from the resident URL. There is no separate QR-generation backend endpoint.

## What happens during assignment and research?

```mermaid
sequenceDiagram
    participant Admin as Admin screen
    participant API as FastAPI
    participant DB as Database
    participant Team as Research team
    participant Inspector as Inspector screen
    Admin->>API: POST assign (inspectorId, targetDate)
    API->>DB: Store assignment and notification
    API->>DB: Create research_run, attach researchRunId
    API-->>Admin: Assigned request response
    API->>Team: Start in-process background research
    Team->>DB: Read property-scoped promoted evidence
    Team->>Team: Resolve entity, research gaps, Critic review
    Team->>DB: Save evidence, trace and final run status
    Inspector->>API: GET run / GET agent-brief
    API-->>Inspector: Current status and permitted evidence
```

### The four agents

| Agent | What it does | What it does not decide |
| --- | --- | --- |
| Orchestrator | Recalls knowledge, plans factor work, runs bounded parallel tasks, reads gaps and stops after at most two extra rounds | Human approval or the published score |
| EntityResolver | Checks building identity using supplied property context and map candidates; pauses ambiguous cases | Whether a building is good to buy |
| Researcher | Checks memory first, searches/fetches public sources and extracts quotations/signals | Inspector scores or final report text |
| Critic | Reviews quotation support, entity match, recency and evidence gaps; marks verified/rejected and promotes verified evidence | Final human conflict resolution |

These run inside the FastAPI process using Python orchestration and Gemini calls in live mode. They are not four independently deployed services. Independent factor work is bounded to three concurrent tasks in the current implementation.

### What shared memory means here

1. Evidence is grouped by property ID.
2. New evidence starts unverified.
3. Critic checks it against source text.
4. Only verified items are promoted.
5. On later visits, Researchers look for recent promoted knowledge before researching again.
6. Sources older than the reuse window, or missing information, need fresh research.

With `MEMORY_BACKEND=local`, the adapter uses database collections. With `MEMORY_BACKEND=meko`, it uses Meko’s MCP tools and keeps a database mirror. Remote failure switches that run to local fallback and updates `/meta` so the UI can show it.

The mirror is important: Meko’s agent label is not a property-access boundary, and its recent-memory listing is not a complete export. The app enforces property scope and verified status itself. Inspector inputs are not sent into this memory interface.

### Offline and live results mean different things

| Mode | What actually happens |
| --- | --- |
| `python run.py --offline` | Mock Gemini, local memory and seeded in-memory data; no live research |
| Sample property with cached replay enabled | Labeled sample evidence/trace can be reused or replayed; model tokens remain zero |
| Newly created non-sample property in mock mode | No fictional web evidence is attached; missing research is recorded explicitly |
| Live Gemini/search/Meko configured | Real external calls, timeouts, source checks and credential-dependent results |

No source found is stored as an explicit `not_found` outcome. It is not supporting evidence and cannot manufacture an agent score. A completed research run can therefore have low coverage.

## How scores and reconciliation work

The exact seven keys are:

| UI factor | API/storage key |
| --- | --- |
| Water supply | `water_supply` |
| Power backup | `power_backup` |
| Cleanliness | `cleanliness` |
| Drainage & waterlogging | `drainage_waterlogging` |
| Noise & quiet | `noise` |
| Security | `security` |
| Amenities & commute | `amenities_commute` |

### 1. Inspector score

The inspector enters 0–5 or leaves a factor unassessed. Its record includes a value, unit, source, resident count, note, score and attached media IDs. The backend validates these fields. AI does not fill or overwrite the inspector’s numeric score.

### 2. Agent score

An agent score requires at least two verified, nonduplicate sources for a factor. Duplicate URLs/content do not supply independent corroboration. Stale evidence outside the scoring window is excluded.

Gemini can extract a structured signal, but code maps that signal to a number:

| Signal | Code-mapped anchor |
| --- | --- |
| Severe issues | 1 |
| Frequent issues | 2 |
| Some gaps | 3 |
| Reliable provision | 4 |

The conservative lowest supported anchor is used. Agent scores cannot be 0 or 5. With fewer than the required verified sources, the agent score is null. Source diversity, known publication recency and count determine agent confidence.

### 3. Compare tracks for each factor

| Available inputs | Status | Final-score behavior |
| --- | --- | --- |
| Inspector and agent, gap no more than 1 | Agreement | Weighted mean |
| Inspector and agent, gap greater than 1 | Conflict | Final score waits for human resolution |
| Inspector only | Inspector only | Uses inspector input |
| Agent only | Web only | Uses agent anchor, with limited confidence |
| Neither | Missing | No score; excluded from overall mean |

For agreement, the default formula is:

```text
finalScore = 0.6 × inspectorScore + 0.4 × agentScore
```

For example, inspector 4 and agent 3 produce 3.6 with the default weight. The inspector weight is 0.5 for high-confidence agent evidence, 0.6 for medium, and 0.75 for low, using the default configuration.

For a conflict such as inspector 5 and agent 2, the system does not quietly average them. The inspector chooses the confirmed final score and writes a note. Fractional gaps between 1 and 2 are also treated as conflicts in this implementation.

### 4. Overall score and coverage

```text
overallScore = sum(factorWeight × available finalScore)
               / sum(weights for factors with a finalScore)
```

The current factor weights are equal. Missing scores are excluded, not treated as zero. A genuine scored zero is included.

Coverage is reported separately. Inspector coverage counts inspector-scored factors; agent coverage counts factors with valid agent scores; both-track coverage counts factors that have both. The finalized report’s score coverage describes available final factors.

Resident means remain a third reference. They can lower confidence or trigger QC when they strongly differ, but are not silently averaged into this formula.

### 5. Confidence and tags

Confidence describes corroboration, not a guarantee. It considers both-track coverage, agreement, source strength/recency and resident divergence. An acknowledged research failure forces low confidence.

“Good for families,” “Good for elderly,” and “Good for working professionals” come from deterministic rules over the relevant final factors. Every required factor must be present and meet its threshold. Seller questions come from templates for low or missing factors unless the inspector supplied an edited list.

## What happens when a report is published?

The frontend approval checkbox is only the start. The backend checks the actual record again.

1. Confirm the caller is the original inspector or admin.
2. Require `inspectorApproved=true`.
3. Require a saved final summary.
4. Require visit date/time, season and time-of-day context.
5. Require the configured minimum inspector-scored factors, default four.
6. Require review acknowledgment if an AI draft exists.
7. Confirm the request is still assigned to the inspection’s inspector, not cancelled.
8. Check research status: complete, or failed/unavailable with explicit acknowledgment.
9. Recompute reconciliation and reject unresolved conflicts.
10. Compute final overall score, coverage, tags and default seller questions.
11. Mark the inspection published, timestamp it and record a new version/revision.
12. Update the property’s verified status and latest-published aggregates.
13. Complete the inspection request.
14. Create follower notifications.
15. Queue background QC and resident-summary regeneration.

The report can be visible before the background checks finish. They do not approve publication and do not change its scores.

Repeated publication of the same approved report is idempotent: it preserves the published version and repairs side effects without duplicating follower notifications. Writes span multiple collections; this MVP uses one API worker and deterministic IDs/locks rather than a durable transactional job system.

Published report selection uses publication time for “latest”; the history chart orders visits by their visit date. Earlier published inspections stay in history.

### Why editing can clear your previous review

If factor evidence or visit context changes in a draft, an older AI summary may no longer describe it. The backend clears that AI/final review state. Resolving a factor also clears prior final approval. Generate/review the draft or enter final text again after the evidence is settled.

Version numbers protect concurrent edits. The frontend sends the last known `version`; if another save already changed the record, the backend returns a 409 conflict instead of silently overwriting it.

## Reviews, summaries, ranking and the assistant

### Resident submission internals

1. The backend checks the capability token, open status, expiry and remaining capacity.
2. It validates factor keys, rating range, comment length and optional fields.
3. It hashes IP/user-agent using an HMAC secret and checks one submission per device/link.
4. It detects phone, email and some name-like patterns without silently stripping the text.
5. It saves a published review or a pending privacy-held review.
6. It updates the property’s published-review count.
7. At the configured batch threshold, it schedules summary regeneration.

Public review responses omit the device hash and link ID. Only published reviews contribute to the public list, aggregates and summary.

### Review-summary internals

1. Load published reviews belonging to this property.
2. If fewer than three exist by default, return insufficient data and no summary.
3. Ask Gemini for themes referencing review IDs, using delimited untrusted review text.
4. Validate structured output.
5. Remove unknown review IDs and themes without valid supporting IDs.
6. Compute counts from the validated IDs in Python, not from a model-written number.
7. Add code-computed inspector/resident differences and reconciled web differences where available.
8. Store the summary with its source-review IDs, model and generation time.

Counts such as “5 of 7 residents” refer to the review set used for that summary. A cached summary can precede the next review batch. Hiding a review immediately invalidates cached themes, even if live AI regeneration then fails.

### Personalized-ranking internals

`POST /rank` loads only published property reports. It uses reconciled final factor scores where available, applies the supplied priority weights, excludes missing/zero-weight factors, and returns per-factor contributions and weighted coverage. Ties use property ID for deterministic ordering.

The optional explanation receives the computed numbers. It does not calculate the order and does not change any report.

### Assistant internals

The allowed tools are `search_properties`, `get_property_report`, `get_review_summary`, `compare_properties`, `get_nearby_places`, `get_questions_for_seller`, and `rank_properties`.

In live mode, Gemini requests tools through native function calling. The backend validates the tool name and arguments, executes the permitted database reads/calculations, returns their results, and runs at most five tool-loop iterations. A final structured response is validated. Citation dates and review counts come from canonical database values rather than model-written versions.

In mock mode, a deterministic tool path and canned answer make the offline flow repeatable. That demonstrates the API, permissions and trace plumbing; it is not evidence that a live model researched a claim.

### QC internals

Rule checks identify cases such as inspector/resident gaps, perfect scores without photos, duplicate photo hashes, limited visit context, missing sources, persistent inspector/agent divergence, and references to missing/rejected evidence. Gemini can add advisory contradiction flags, but cannot edit a score.

If the AI check is unavailable, deterministic rule flags are retained and an unavailable-check flag explains the limitation. Admin resolution records a decision and note. It does not rewrite published evidence.

## Where the data lives

The persistent backend uses MongoDB collections, accessed through Motor. It does not currently use SQL tables. Offline mode supplies the same collection interface in memory.

| Collection/storage | Stores |
| --- | --- |
| `users` | Demo identities and roles |
| `properties` | Property details, latest-report pointer, aggregates, nearby cache |
| `inspection_requests` | Requester, assigned inspector, target date, status and research-run link |
| `inspections` | Visit context, original factors, AI draft, final text, approval, published snapshot, versions/revisions |
| `media` plus `uploads/` files | File metadata/hash/time in DB; actual image bytes on disk |
| `resident_links` | Feedback tokens, expiry, capacity and response count |
| `reviews` | Resident ratings/comments, moderation state and private device hash |
| `review_summaries` | Generated themes and the exact review IDs used |
| `follows`, `notifications` | Subscriptions and user-specific updates |
| `qc_flags` | Advisory quality findings and admin decisions |
| `research_runs`, `run_trace` | Research status, identity candidates, usage/savings and agent activity |
| `evidence_items` | Source-backed claims, quotes, URLs, dates, status and Critic notes |
| `agent_memory` | Property-scoped local memory/mirror and promotion state |
| `reconciliations` | Original/agent/reference values, gap, final score and resolution audit |
| `memory_scopes`, `system_state` | Remote memory conversation mapping and active memory-health state |

Draft images are served through an authorized endpoint, not a public static upload directory. After publication, the inspection’s media can be public. S3/Spaces is not implemented in this version; local files need separate persistence planning for deployment.

## Common questions and blocked steps

| Question/problem | Explanation and next action |
| --- | --- |
| “Why can’t I see an unverified property from another buyer?” | It remains private to its requester/admin until publication. Use the correct account. |
| “My assignment is missing.” | Check which inspector was assigned. Cedar and Maple are different users. Also check whether the request was completed or cancelled. |
| “The agent score is blank.” | Fewer than two usable verified sources, missing/stale evidence, or an older published report without reconciliation can explain it. Blank is not zero. |
| “Research completed, but some factors have no evidence.” | Complete means the bounded attempt ended. Read the gap report and record limitations. |
| “Research is waiting for confirmation.” | The assigned inspector/admin must verify a candidate building. Publication remains blocked. |
| “Meko says local fallback.” | A remote operation failed or credentials are unavailable; the DB-backed local adapter is being used. Read `/meta` and the run trace. |
| “Tokens used are zero.” | Expected in mock/cached replay. Savings are a separate estimate. |
| “I saved an AI draft; why can’t the buyer see it?” | A draft is private. Final review and explicit publication are still required. |
| “Publish is disabled or rejected.” | Check visit context, minimum scores, saved final text, AI review, conflicts, research status, approval and active assignment. The backend is authoritative. |
| “My final summary disappeared after an edit.” | Evidence changed, so the prior review was invalidated. Save/review final text after the edits settle. |
| “A score-save returns 409.” | The inspection version changed. Reload/read the current record before retrying. |
| “A resident’s review is not public.” | It may be pending privacy moderation or hidden. Only published reviews enter public aggregates. |
| “Resolving QC did not change the score.” | That is intentional. QC decisions and report corrections are different records/workflows. |
| “Nearby places did not change after refresh.” | Sample properties use seeded data; live provider failure returns cached data. Missing coordinates also prevent lookup. |
| “My new property has no sample web evidence.” | Cached fictional evidence is restricted to sample properties. Live research needs configured services and real sources. |
| “All my demo work disappeared.” | Offline storage resets when the backend stops. Use configured persistent MongoDB for durable work. |

The current app is a single-worker MVP. Research and publish background work are in-process tasks. Interrupted queued/running research is marked failed at startup, with partial evidence retained. Spot checks, disputes, durable job queues and S3 storage remain outside the implemented flow.

## Where to read the code

Paths below are relative to `proptrust`.

| Area | Files |
| --- | --- |
| Typed HTTP client/session token | `frontend/src/lib/api.ts`, `frontend/src/lib/types.ts` |
| Query cache, theme, mutation feedback | `frontend/src/components/providers.tsx` |
| Shared navigation/session/meta/notifications | `frontend/src/components/shell.tsx` |
| Buyer screens | `frontend/src/app/properties/`, `compare/`, `rank/`, `assistant/`, `following/` |
| Buyer create/request dialogs | `frontend/src/components/property-actions.tsx` |
| Admin screens | `frontend/src/app/admin/requests/`, `admin/research/`, `admin/qc/` |
| Inspector workflow and serial autosave | `frontend/src/components/inspection-workspace.tsx` |
| Public resident form | `frontend/src/app/resident/[token]/page.tsx` |
| API factory/errors/CORS/metadata | `app/main.py`, `app/config.py` |
| Auth, roles and JWTs | `app/auth.py`, `app/routers/auth.py` |
| Property/request/inspection endpoints | `app/routers/properties.py`, `requests.py`, `inspections.py` |
| Reviews/follows/notifications endpoints | `app/routers/community.py` |
| Rank/assistant/QC/nearby endpoints | `app/routers/intelligence.py` |
| Research/brief/reconciliation endpoints | `app/routers/research.py` |
| Publish pipeline and version history | `app/services/inspections.py` |
| Rubric, score calculation, tags, questions | `app/services/scoring.py`, `tags.py`, `questions.py` |
| Research orchestration and tools | `app/research/service.py`, `agents.py`, `web_tools.py` |
| Meko/local memory boundary | `app/research/memory.py` |
| Agent anchors, reconciliation and confidence | `app/research/reconciliation.py` |
| Structured Gemini output, mocks and prompts | `app/ai/gemini_client.py`, `schemas.py`, `mock.py`, `prompts.py` |
| Buyer assistant tool loop | `app/ai/assistant.py`, `tools.py` |
| Review integrity/summary and QC | `app/services/reviews.py`, `summaries.py`, `qc.py`, `qc_rules.py` |
| Demo data/startup | `scripts/seed.py`, `app/research/seed.py`, `scripts/offline_demo.py`, `run.py` |
| Backend workflow tests | `tests/test_api.py`, `test_phase1.py`, `test_research.py` |
| Browser-driven role walkthrough | `frontend/e2e/demo.spec.ts` |

For hands-on learning, follow one action from its screen to `api.ts`, then its router, then its service and stored document. **Request an inspection**, **Resolve this factor**, and **Publish report** are useful starting examples because they show the main human handoffs and the backend’s decision boundaries.
