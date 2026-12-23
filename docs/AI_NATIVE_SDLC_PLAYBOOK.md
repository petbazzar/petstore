# AI-native SDLC playbook for Doggy / Uyimo

This playbook adapts Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook) to the Uyimo marketplace. Claude can draft artifacts, implement approved plans, and collect evidence. Humans approve product scope, risk decisions, merges, and releases. A model's review is not a release approval.

## Start here

- **Understand the change.** Check the [system flows](SYSTEM_FLOWS.md) and the actual code. One FastAPI [backend](../backend/) serves the Next.js [customer](../frontend/), [shop](../shop-portal/), and [admin](../admin-portal/) portals. PostgreSQL schema and migrations live in [`database/`](../database/). A shared API change can affect more portals than the one named in the request.
- **Choose the level of review.** For a docs fix or small, reversible change, a PR with intent, acceptance checks, and results is enough. For a cross-service feature, link an intent, spec, and build plan. Treat authentication and role changes, personal data, checkout/inventory/order state, and database migrations as high risk: require an independent human reviewer, relevant staging evidence, and an explicit rollout and recovery plan.
- **Keep one record.** Use the existing issue for requests and discussion. Store durable specs in [`docs/specs/`](specs/) and link the issue, spec, PR, and release or incident records. Use the [templates](SDLC_TEMPLATES.md); small changes may combine sections in the PR instead of creating separate files.
- **Set the boundary before starting.** [`CLAUDE.md`](../CLAUDE.md) imports the repo's [`AGENTS.md`](../AGENTS.md). Give Claude only the access it needs for the current stage. Use synthetic fixtures, sanitized logs, and disposable test databases. Don't paste secrets, OTPs, tokens, customer records, or production dumps into prompts, commits, or evidence. Production actions belong to authorized operators.

## The six-stage loop

### 1. Plan: agree on intent

**Input:** User request, issue, or sanitized incident record. **Output:** Reviewed `intent.md` or an equivalent issue section.

Have Claude summarize the problem in the requester's terms, name the affected roles and journeys, and draft observable acceptance criteria and non-goals. Separate confirmed requirements from assumptions. A product owner or maintainer resolves open scope questions and accepts the intent before design starts.

### 2. Design: decide what changes and what must stay true

**Input:** Accepted intent. **Output:** Approved `spec.md` or feature spec under `docs/specs/`.

Use Claude to trace the relevant portal, API, and database flow. Document changed contracts, authorization and ownership boundaries, failure and retry behavior, and compatibility during rollout. For data changes, state which migration is required, which app versions can run before and after it, and how to recover if the release fails. Map acceptance criteria to checks. The technical owner approves the design; an independent human reviewer reviews high-risk boundaries before build.

### 3. Build: implement the agreed design

**Input:** Approved design. **Output:** Build plan, focused diff, regression tests, and updated docs.

For cross-service or high-risk work, start in Claude Code Plan Mode with no edits. Ask for affected paths, implementation order, test commands, and blockers. After a maintainer approves the plan, implement in small slices and add regression checks with the behavior change. Use the portal's `ActionButton` or `ActionForm` for new async controls and return or await the work so the pending state lasts. If the work changes scope, contracts, or risk, return to Design instead of silently expanding the diff.

Example planning prompt:

> Read `AGENTS.md` and the accepted intent/spec. Without editing, trace the affected roles from portal to API to database. Separate verified current behavior from assumptions. Propose the smallest change, exact test commands with working directories, migration and rollout order, and any decisions that need human approval.

### 4. Test: produce evidence, not a green summary

**Input:** Diff and acceptance criteria. **Output:** Test results tied to the criteria in the PR.

Run the narrowest checks that cover the touched behavior. For high-risk changes, verify the affected roles and failure paths in staging with test data: for example, customer vs. shop vs. admin access, duplicate submits or retries, out-of-stock items, or cancellation effects on inventory and totals. Record each command, working directory, environment, and result. Mark skipped or blocked checks with a reason and owner; a release-critical check that has not run is not a pass. Have a reviewer or separate agent compare the results with the acceptance criteria; a human owns the decision to advance.

| Change | Working directory | Check |
| --- | --- | --- |
| Async controls in any portal | `frontend` | `node --test action-controls.test.cjs` |
| OTP/auth | `backend` | `.venv312/Scripts/python.exe -m unittest test_otp -v` |
| COD item cancellations | `backend` | `.venv312/Scripts/python.exe -m unittest test_order_item_cancellations -v` |
| Location/serviceability | `backend` | `.venv312/Scripts/python.exe -m unittest test_serviceability -v` |
| TypeScript in a touched portal | `frontend`, `shop-portal`, or `admin-portal` | `npx tsc --noEmit --incremental false` |
| Release build of a touched portal | That portal's directory | `npm run build` |

The Python examples use the Windows virtual environment; elsewhere use the configured Python with [`requirements.txt`](../backend/requirements.txt) installed. The OTP and serviceability database tests require `OTP_DB_TESTS=1`; COD cancellation database tests require `COD_DB_TESTS=1`. Set the relevant flag and point `DATABASE_URL` at a disposable PostgreSQL database, not a shared or production instance. Report results from the database tests separately from the default runs that skip them.

### 5. Deploy: review, release, and confirm

**Input:** Reviewed PR, verification evidence, and a rollout plan. **Output:** Human approval and a release record with the deployed revision and smoke results.

1. **Before merging:** Confirm the release owner, target environment, exact revision, migration ordering, staging results, and rollback triggers. The checked-in [Render blueprint](../render.yaml) defines the API with auto-deploy enabled and health path `/api/health`. Each portal has a Vercel build manifest ([customer](../frontend/vercel.json), [shop](../shop-portal/vercel.json), [admin](../admin-portal/vercel.json)); verify actual branch triggers and environment settings with the release owner. If merge can trigger deployment, hold the merge until prerequisites are complete.
2. **Handle schema and config first where required:** On an existing database, apply [migration 004](../database/migrations/004_order_item_cancellations.sql) before deploying API code that needs it. For restricted OTP deployments, follow [the project instructions](../AGENTS.md) and arrange [migration 003](../database/migrations/003_email_otp_login.sql) ahead of time. Validate portal `BACKEND_INTERNAL_URL`, keep production test OTP and admin demo login disabled, leave admin bootstrap credentials unset, and keep provider credentials backend-only.
3. **Smoke-test the deployed revision:** Check `GET /api/health` (expect `status: "ok"`). It does not prove database connectivity or a working user journey. Verify the affected portal and an approved end-to-end flow in staging; production smoke checks should be non-destructive unless the release owner explicitly authorizes otherwise. Record the API and portal versions checked, results, and observation window.
4. **If a release check fails:** Pause further rollout and notify the release owner. Redeploy the last known good application revision only if it is compatible with the deployed schema. Do not reverse or drop a migration by default; use the approved forward fix or data recovery plan if the previous revision is incompatible.

### 6. Maintain: turn production findings into the next intent

**Input:** Release signals, support reports, or incidents. **Output:** Incident or follow-up record linked to a new intent, regression test, or playbook update.

Before rollout, the release owner names a monitoring window, signals, thresholds, and response owner. For example, watch API failures, OTP delivery and verification errors, or failed COD submissions, depending on the change. If a threshold is breached, the human owner handles mitigation. Claude may summarize sanitized evidence and draft a follow-up with expected versus observed behavior, impact, and open questions. After recovery, link the incident to the corrective PR and add a regression check or document why no code change is needed.

## Adoption and enforcement

Start with manual handoffs, the existing test commands, and human PR review. Use the PR to track time from intent to approval, skipped required checks, and post-release regressions; review those periodically to find the next bottleneck. `.claude` hooks, agent evals, required CI checks, and automated monitoring are future options in this playbook, not controls installed by these docs. If automated gates are added, keep them versioned, test that they block on failure, and keep production credentials and approval outside the agent session.
