# Doggy / Uyimo project instructions

@AGENTS.md

- For behavior changes, read the [AI-native SDLC playbook](docs/AI_NATIVE_SDLC_PLAYBOOK.md) and the relevant part of the [system flows](docs/SYSTEM_FLOWS.md). Confirm documented behavior against the code and migrations.
- For cross-service or high-risk work, use Plan Mode before editing. Identify affected roles, API and schema contracts, tests, and rollout order. Ask for approval before implementing unresolved scope or high-risk design decisions.
- Use synthetic or redacted data. Never share secrets, OTPs, tokens, or personal data with the agent. Do not deploy, connect to production data, or execute migrations against shared databases from a Claude session.
- In your handoff, report what changed, exact checks and outcomes (including skips), and any release steps or approval still required.
