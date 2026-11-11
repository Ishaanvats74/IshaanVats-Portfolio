# PropTrust demo — exact click path

Start the backend and frontend using README.md. Open http://127.0.0.1:3001/login. Prepare separate windows for Buyer, Admin and Inspector, or use the top-right account menu → **Switch demo role**. All data in this walkthrough is fictional.

## Complete workflow

1. **Buyer → I’m a home buyer → Fable Court 1 → Follow property → Request an inspection → Send request.** The request appears as pending. The existing report remains available while a new visit is arranged.
2. **Admin → I’m an administrator → Inspection requests.** Find the new pending Fable Court 1 row → **Assign inspector** → choose **Cedar Demo**, select a target date/time → **Assign & start research**.
3. In that row, click **View research**. The sample property has promoted cached evidence. See Orchestrator recall, independent factor tasks, Critic review, memory hits and the estimated tokens-saved counter. Mock model tokens are zero. Cached `.invalid` source links are labeled sample fixtures.
4. **Inspector → I’m an inspector → My assignments → Open workspace** on the new Fable Court 1 request. Cedar Demo is inspector 1; the inspector dropdown on the login page lets you select the account.
5. **Agent pre-brief:** inspect claims/links without seeing computed scores. Click **Create resident link**, then **Copy link**, **Download QR**, or **Open resident form**.
6. **Resident (no login):** open that link in another window or phone viewport → tap ratings for one or more factors → add a short experience → **Share my experience**. A normal review succeeds; a phone/email example is held for moderation. Reusing the same device/link is rejected. Do not submit real personal information.
7. Back in the inspector workspace, click **2 Inspector scores**. Set visit date/time, time of day and season. Set **Water supply = 5**, and **Power backup, Cleanliness, Security = 4**. Record actual values/notes as desired. Each edit autosaves serially with a version check. Optional: **Add evidence photo** for a factor. Resident aggregate counts/means are a separate sidebar reference; **Prefill resident ratings** retains the resident-reported source label.
8. Wait for **All changes saved** → **Submit scores & reveal agents** → **Submit & reveal**. The water factor has a conflict: inspector 5 versus cached agent 2. The original inspector score is preserved.
9. In the water conflict, enter **Confirmed final score = 3** and a note such as **“The visit confirms a short daily schedule; the sample sources report recurring interruptions.”** → **Resolve this factor**. The resolution note becomes part of the final report.
10. **Continue → Generate AI draft.** Review AI source references and each observation. Check only observations you accept. Unchecked observations are removed. Check **I reviewed all AI observations**. Edit **Final summary** to state what is established and what remains missing. Optionally edit seller questions, one per line → **Save final text & review**.
11. On **Review & publish**, check the coverage, visit context, conflict and research checklist. Check **Inspector approval** → **Approve & publish report** → **Publish report**. The request completes, followers are notified, and background QC/summary refresh runs. If a live run fails, the explicit unavailable-evidence acknowledgment is required and confidence becomes low. A running or ambiguous run blocks publication.
12. **Buyer → Fable Court 1.** See separate Inspector / Agents / Final factor columns, the water resolution, source links and dates, coverage/confidence, visit history, seller questions, resident summary/counts and nearby places. Open the notification from Following & updates.
13. **Compare → choose Fable Court 1 and Fable Court 2.** Review side-by-side factor bars and missing-data differences. **Your priorities → choose properties → adjust sliders → Rank by my priorities.** The computed order and contribution weights stay separate from the optional AI explanation.
14. **Ask PropTrust → select the two properties → Compare these properties.** Open citation chips and **What I looked up**. Ask for investment advice to demonstrate the brief advice refusal.
15. **Admin → Quality control.** Filter **High** or **Inspector resident gap** → **Review & resolve** → enter a required note → **Save quality decision**. The flag decision does not edit the inspection. Use the inspection ID to run QC again if needed.
16. **Admin → Property library → a report → Administrator utilities** to regenerate its review summary or refresh nearby places. **Quality control → Review moderation → choose a property** to inspect privacy-held text and hide a review.

## Fast seeded-conflict path

To demonstrate reconciliation immediately: Login → inspector dropdown **Maple Demo · Inspector 2 · Seeded conflict** → **I’m an inspector** → **Open workspace** → **3 Reconciliation** → **Submit & reveal**. Resolve Water supply (5 versus 2) with a final score and note, then continue through AI draft/final review and publication. This seeded draft already has visit context and scores; it remains unpublished until explicitly approved.

## Additional checks you can show

- Buyer → **Add a property** creates a private unverified stub. Only the requester/admin can browse it until publication. The assigned inspector receives only its authorized request/workspace context.
- Buyer → **Following & updates** → cancel a pending/assigned request. A cancelled request cannot publish.
- Open `/resident/sample-only-resident-token-5` to submit a fictional review. Fable Court 5 starts below the summary threshold and shows **Not enough reviews yet**.
- Admin/Inspector → **Research monitor** shows sample evidence, verified/rejected/not-found filters, trace and memory status. In live mode an ambiguous building shows candidates and pauses until an authorized inspector/admin confirms one.
- Switch the theme using the top-bar theme button. On mobile, open the navigation menu; the resident form needs no navigation or login.

## Automated replay

From `frontend`: `npm run test:e2e`. It uses dedicated ports 18000/13001, an isolated `.next-e2e` build and a fresh in-memory backend, so it does not alter your already-running app. The suite drives the four roles and the seeded conflict, and checks mobile overflow and keyboard rating controls. No frontend API fixtures or network stubs are substituted.
