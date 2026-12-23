# SDLC artifact templates

Copy the relevant blocks into an issue, spec, or PR as described in the [playbook](AI_NATIVE_SDLC_PLAYBOOK.md). Link to earlier decisions instead of repeating them. For a small change, combine the intent and verification sections in the PR. Use redacted links or summaries for sensitive evidence.

## Intent (`intent.md` or issue)

```markdown
# Intent: <change>

- Owner and source issue:
- Problem and who is affected:
- Desired outcome:
- Acceptance criteria (AC-1, AC-2, ...):
- Non-goals and constraints:
- Open questions:
- Approval (who, decision, date):
```

## Design (`spec.md` or feature spec)

```markdown
# Design: <change>

- Accepted intent:
- Current flow (roles, portals, API, database; evidence links):
- Proposed behavior and contracts:
- Authorization, data handling, and failure/retry behavior:
- Schema and compatibility plan (required migrations and ordering):
- Acceptance criterion -> verification check:
- Risk level, unresolved decisions, and reviewer approval:
```

## Build plan (`plan.md` or PR section)

```markdown
# Build plan: <change>

- Approved spec or intent:
- In-scope paths and implementation order:
- Regression tests and documentation to update:
- Verification commands and working directories:
- Dependencies, blockers, or approval needed before edits:
```

## PR and release record

```markdown
# Change and release: <change>

- Intent/spec, risk level, and affected roles/services:
- Summary, behavior changes, and non-goals:
- Verification (criterion | command/check | directory/environment | result/evidence):
- Skipped or blocked checks (reason, impact, owner):
- Reviewer approvals:
- Release owner, target environment, and revision(s):
- Schema/config prerequisites and rollout order:
- Smoke checks, monitoring window and thresholds:
- Stop/rollback trigger and recovery plan (include schema compatibility):
- Actual release time, smoke results, and follow-up:
```

## Incident and follow-up

```markdown
# Incident: <symptom>

- Owner, time window, affected roles/services, and revision:
- Expected vs. observed (sanitized evidence):
- User impact and severity:
- Mitigation, recovery time, and how recovery was verified:
- Known cause vs. hypotheses and open questions:
- Follow-up intent, regression check, or documentation update:
```
