# Repository-wide AI contributor instructions

Read and follow the repository-root `AGENTS.md` before researching, editing, reviewing, or proposing changes. It is the authoritative source for capability boundaries, IVS-0R evidence handling, security, privacy, Git workflow, and approval requirements.

Repository-specific constraints:
- Read `README.md` and the relevant `research/` and `governance/` records before changing behavior.
- Treat documented NOT IMPLEMENTED items as unavailable until code and tests prove otherwise.
- Keep discovery candidates PENDING until original-source review and explicit human acceptance.
- Preserve negative results, provenance, prior decisions, and unrelated work.
- Use a dedicated branch and PR; never change `main` directly or merge without explicit authorization.
- Do not claim tests or actions ran unless execution evidence exists. Report limitations and unverified behavior explicitly.
- Do not weaken safety controls, enable arbitrary-host fetching, or add credentials/private data.
