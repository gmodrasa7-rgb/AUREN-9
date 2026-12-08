# AUREN-9 GEAR — AI Programmer & Engineering Research Sources
## AI 개발자·프로그래머·소프트웨어/AI 엔지니어 조사 출처 등록부

- Registry ID: `AUREN-GEAR-SOURCES-2026-11-20`
- Reviewed: 2026-11-20
- Status: `SOURCE_CANDIDATES_REGISTERED` (not scientific validation)
- Scope: AI agents, coding agents, LLM applications, model engineering, software architecture, reliability, security, evaluation, deployment, and developer practice.
- Policy: free/public reading sources first; no paid subscription, account creation, API usage, scraping, or external publication is authorized by this registry.

This register expands AUREN-9's discovery surface. It does **not** assert that all listed sites are equally authoritative, that community posts are true, or that every project remains actively maintained. Verify each source's current status, terms, and date at the time of use.

## 1. Primary technical sources — highest priority

These are first-party documentation, official engineering forums, standards, or project repositories. Use them to establish what a vendor or project documents, implements, supports, or has changed. They are not independent proof of performance claims.

| ID | Source | URL | Primary use |
|---|---|---|---|
| GEAR-AI-001 | OpenAI Developer Community | https://community.openai.com/ | API, Agents SDK, Codex, tool calling, developer implementation questions |
| GEAR-AI-002 | Google AI Developers Forum | https://discuss.ai.google.dev/ | Gemini API, Gemma, AI Studio, Antigravity, TensorFlow/Keras |
| GEAR-AI-003 | Hugging Face Forums | https://discuss.huggingface.co/ | Open models, Transformers, datasets, inference, training, deployment |
| GEAR-AI-004 | LangChain Forum | https://forum.langchain.com/ | LangChain, LangGraph, agent workflows, retrieval, LangSmith |
| GEAR-AI-005 | LlamaIndex Community | https://www.llamaindex.ai/community | RAG, data agents, indexing, connectors, document workflows |
| GEAR-AI-006 | Cursor Community Forum | https://forum.cursor.com/ | AI-assisted coding, IDE workflows, model behavior, bugs and support |
| GEAR-AI-007 | Anthropic developer documentation | https://docs.anthropic.com/ | Claude API, tool use, agent and coding workflows; pair with official project repositories |
| GEAR-AI-008 | Microsoft Agent Framework | https://github.com/microsoft/agent-framework | Current Microsoft agent orchestration, .NET/Python implementation and issues |
| GEAR-AI-009 | Model Context Protocol specification | https://github.com/modelcontextprotocol/specification | MCP protocol, tool/resource/prompt interoperability and normative changes |
| GEAR-AI-010 | MLOps Community | https://mlops.community/ | Production ML/LLM operations, practitioner talks, deployment and operations cases |

## 2. Open-source implementation and engineering traces

Use repositories, release notes, issues, pull requests, discussions, tests, and commit history to inspect real implementation choices and failure reports. A repository's existence or popularity is not evidence of quality.

| ID | Source | URL | Primary use |
|---|---|---|---|
| GEAR-OSS-001 | GitHub AI Agents collection | https://github.com/collections/ai-agents | Discover agent frameworks and implementation repositories |
| GEAR-OSS-002 | GitHub AI Agents topic | https://github.com/topics/ai-agents | Search current open-source agent implementations; filter by recent activity |
| GEAR-OSS-003 | Cline repository discussions | https://github.com/cline/cline/discussions | Coding-agent tool use, IDE integration, bug reports and user workflows |
| GEAR-OSS-004 | Aider repository | https://github.com/Aider-AI/aider | Terminal coding agent, repository mapping, edits, test and benchmark practices |
| GEAR-OSS-005 | Microsoft Agent Framework repository | https://github.com/microsoft/agent-framework | Source-level implementation, releases, issues, examples and migration direction |
| GEAR-OSS-006 | vLLM repository | https://github.com/vllm-project/vllm | Model serving, throughput, batching, performance and production issues |
| GEAR-OSS-007 | Ollama repository | https://github.com/ollama/ollama | Local model execution, packaging, deployment and compatibility |
| GEAR-OSS-008 | Open WebUI repository | https://github.com/open-webui/open-webui | Self-hosted LLM interfaces, tool integrations and deployment |
| GEAR-OSS-009 | Qdrant repository | https://github.com/qdrant/qdrant | Vector retrieval and database reliability |
| GEAR-OSS-010 | AutoGen historical repository | https://github.com/microsoft/autogen | Historical multi-agent patterns and migration evidence only |

**Lifecycle warning:** Microsoft AutoGen is archived and no longer actively maintained. Treat it as historical prior art; for new Microsoft-based agent development, start with Microsoft Agent Framework and re-check its current support status. Do not recommend archived AutoGen as a production dependency.

## 3. Independent developer and engineering communities

These sources are useful for discovering practical problems, edge cases, workarounds, and competing practitioner opinions. Posts are anecdotal unless independently reproduced.

| ID | Source | URL | Primary use |
|---|---|---|---|
| GEAR-COM-001 | Stack Overflow — large language model tag | https://stackoverflow.com/questions/tagged/large-language-model | Specific implementation questions and reproducible technical answers |
| GEAR-COM-002 | Software Engineering Stack Exchange | https://softwareengineering.stackexchange.com/ | Architecture, design trade-offs, maintainability and engineering practice |
| GEAR-COM-003 | Hacker News | https://news.ycombinator.com/ | Engineering postmortems, new systems, technical debates; inspect original links |
| GEAR-COM-004 | Reddit r/LocalLLaMA | https://www.reddit.com/r/LocalLLaMA/ | Open-weight models, inference, quantization, hardware and local deployment |
| GEAR-COM-005 | Reddit r/AI_Agents | https://www.reddit.com/r/AI_Agents/ | Agent frameworks, tool use, orchestration, memory and operational failures |
| GEAR-COM-006 | Reddit r/MachineLearning | https://www.reddit.com/r/MachineLearning/ | Research papers, methods, benchmark criticism and ML engineering |
| GEAR-COM-007 | Reddit r/programming | https://www.reddit.com/r/programming/ | General software engineering and developer ecosystem signals |
| GEAR-COM-008 | DEV Community | https://dev.to/ | Practitioner implementation articles; verify claims against code and primary docs |

## 3A. Korean community source — Arca.live

Arca.live is a user-created channel community. Treat it as a **community signal source**, not an editorially reviewed technical publication. Channel quality, moderation, activity, and topic boundaries vary; inspect channel rules and recent posts before relying on material.

| ID | Channel / directory | URL | Primary use | Evidence class |
|---|---|---|---|---|
| GEAR-KR-001 | Arca.live — AI language-model local channel (Alpaca) | https://arca.live/b/alpaca | Local LLM operation, open models, quantization, inference, hardware/VRAM tuning, community experiments | Practitioner reports; independently verify |
| GEAR-KR-002 | Arca.live channel directory | https://arca.live/channels | Discover and verify current AI chat, one-person developer, programming, and other engineering-related channels by their live channel names and rules | Discovery index only; do not guess channel slugs |
| GEAR-KR-003 | Arca.live — AI chat channel (discover through directory) | https://arca.live/channels | Conversational AI tools, model/front-end configuration, user-reported failures and workarounds; confirm the exact channel entry before adding a direct URL | Community signal; not a software engineering authority |
| GEAR-KR-004 | Arca.live — one-person developer channel (discover through directory) | https://arca.live/channels | Solo developer project logs, implementation experience, deployment and maintenance challenges; confirm exact channel entry and current activity before direct registration | Practitioner reports; anecdotal |

### Arca.live collection controls

- Start with public pages and read channel rules; do not automate login, bypass access controls, or scrape private/restricted content.
- Record channel slug, page URL, post ID, author handle only when necessary, post date, access date, and the exact technical claim.
- Prefer posts that include reproducible steps, code, configuration, logs, benchmark methodology, hardware/model versions, and negative results.
- Treat screenshots, self-reported benchmark gains, model rankings, and claims of "2x improvement" as unverified until the method and baseline can be checked.
- Separate AI model engineering from AI image generation, roleplay, and entertainment content; include those only when directly relevant to a defined research question.
- Check for copyright, privacy, personal-data, and security risks. Never copy credentials, private logs, personal information, or copyrighted full text into AUREN.
- Do not infer technical consensus from channel subscriber counts, popular posts, reactions, or anonymous repetition.
- Preserve disagreements and failed experiments; seek corroboration from upstream repositories, official docs, papers, or independent reproductions.
- Because user-generated content and moderation policies can change, re-check current channel rules and availability at each review.

Arca.live's Alpaca channel is registered as a useful Korean-language lead for local-model engineering. It is **not** treated as a verified benchmark provider or a substitute for upstream project documentation.

## 4. Research, architecture, reliability, and safety references

Use these to test whether community claims align with established research, engineering standards, and documented risk controls.

| ID | Source | URL | Primary use |
|---|---|---|---|
| GEAR-REF-001 | arXiv Computer Science — AI | https://arxiv.org/list/cs.AI/recent | New AI/agent research; preprints require quality and replication checks |
| GEAR-REF-002 | ACL Anthology | https://aclanthology.org/ | Peer-reviewed NLP/LLM papers and conference proceedings |
| GEAR-REF-003 | ACM Queue | https://queue.acm.org/ | Software architecture, reliability, distributed systems and engineering practice |
| GEAR-REF-004 | InfoQ AI/ML/Data Engineering | https://www.infoq.com/ai-ml-data-eng/ | Practitioner case studies and architecture reports; vendor claims require corroboration |
| GEAR-REF-005 | OWASP Top 10 for LLM Applications | https://owasp.org/www-project-top-10-for-large-language-model-applications/ | LLM application security threats and mitigations |
| GEAR-REF-006 | NIST AI Risk Management Framework | https://www.nist.gov/itl/ai-risk-management-framework | Risk governance, measurement, monitoring and accountability |
| GEAR-REF-007 | Thoughtworks Technology Radar | https://www.thoughtworks.com/radar | Technology adoption signals; treat recommendations as expert opinion, not proof |

## 5. AUREN GEAR research routing

Route every candidate to the correct evidence class before use:

1. **Official specification/documentation:** establishes documented behavior, API contracts, supported features, and stated limitations.
2. **Source code / tests / commits:** establishes what the inspected revision appears to implement; record repository, commit SHA, file path, and test scope.
3. **Peer-reviewed paper / benchmark:** evidence about the studied setup only; inspect sample, baseline, metrics, confidence intervals, ablations, replication, and conflicts.
4. **Engineering postmortem / practitioner report:** operational lead; preserve context and seek independent corroboration.
5. **Forum / Reddit / Discord / Hacker News post:** anecdotal signal or counterexample candidate, not a verified fact.
6. **Vendor blog / marketing page:** vendor-attributed claim; require independent evidence for comparative or performance claims.

### Mandatory capture fields

For every source candidate record:

- stable source ID and canonical URL;
- source owner/operator and source type;
- title, author/handle if available, publication/update/access dates;
- repository commit SHA, release, version, issue/PR number, or paper DOI where applicable;
- exact claim or question being investigated;
- direct observation separated from author assertion and AUREN inference;
- positive evidence, negative evidence, counterexamples, and missing data;
- source independence/dependency group;
- access terms, license, and redistribution boundary;
- review status: `PENDING`, `ACCEPTED`, `REJECTED`, `DUPLICATE`, or `STALE`;
- next review date and reason for supersession.

### Anti-bias and verification rules

- Never treat stars, votes, topic counts, member counts, or post volume as evidence of technical correctness.
- Do not infer consensus from a few visible posts or search ranking.
- For important engineering claims, seek at least one primary artifact (specification, code, test, paper, issue, or release) and one independent corroborating source where feasible.
- Distinguish vendor support from independent confirmation.
- Preserve failed approaches, regressions, security incidents, and unresolved questions.
- Record negative search results and inaccessible sources as `NOT_FOUND` / `ACCESS_BLOCKED`, not as evidence of absence.
- Re-check mutable URLs, repository maintenance, archived status, and API terms before implementation.
- Do not ingest full copyrighted text, private forum content, credentials, personal data, or paid material without a lawful basis and explicit authorization.

## 6. Initial priority for AUREN-9 GEAR

**P0 — recurring technical signal:** OpenAI Developer Community, Google AI Developers Forum, Hugging Face Forums, LangChain Forum, GitHub AI Agents topic, Microsoft Agent Framework, MCP specification.

**P1 — implementation and operations:** Cursor Forum, Cline, Aider, LlamaIndex, vLLM, Ollama, MLOps Community, Stack Overflow, Software Engineering Stack Exchange.

**P2 — broad discovery and counterexamples:** Hacker News, r/LocalLLaMA, r/AI_Agents, r/MachineLearning, DEV, InfoQ.

**P3 — normative/research validation:** ACL Anthology, arXiv, ACM Queue, OWASP, NIST, Thoughtworks Radar.

Priority is an AUREN research-routing choice, not a ranking of community quality.

## 7. Automation status and limitations

This document is a curated source directory only. It does **not** implement forum crawling, account access, Discord/Slack ingestion, scheduled monitoring, semantic ranking, or automatic acceptance. AUREN's current discovery CLI remains metadata-only for OpenAlex and Crossref; these community URLs must be reviewed manually until a separately tested and authorized connector is implemented.

No API keys, paid services, or personal account credentials are required to read the public pages listed above.
