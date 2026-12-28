# Doggy / Uyimo documentation

| Document | Use it for |
| --- | --- |
| [AI-native SDLC playbook](AI_NATIVE_SDLC_PLAYBOOK.md) | How to plan, design, build, test, release, and maintain changes with Claude and human approval. |
| [SDLC templates](SDLC_TEMPLATES.md) | Copy-ready intent, design, build plan, PR/release, and incident records. |
| [System flows](SYSTEM_FLOWS.md) ([PDF](SYSTEM_FLOWS.pdf)) | Marketplace architecture, role-specific journeys, APIs, and data flows. Start with the Markdown for edits. |
| [Repeat and recurring orders spec](specs/repeat-recurring-orders.md) | Example of a feature design; do not use it to infer what is deployed. |
| [Exact delivery location spec](specs/exact-delivery-location.md) | Proposed: exact-pin-only locations, post-order delivery change endpoint, shop map/WhatsApp tools. |
| [Repository verification and operating constraints](../AGENTS.md) | Project commands and current requirements for auth, migrations, and portal changes. |
| [Claude Code project instructions](../CLAUDE.md) | The repo-specific instructions Claude Code loads, including `AGENTS.md`. |

When a change alters product behavior or an operational procedure, update the relevant Markdown in the same PR. Check current behavior against the code, tests, and migrations before changing the docs.
