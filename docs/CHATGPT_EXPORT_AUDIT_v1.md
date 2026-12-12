# Branch-complete private ChatGPT export audit

## Purpose
The offline tool tools/audit_chatgpt_export.py creates a local inventory of all observable export nodes. It is deliberately separate from import_chatgpt_export.py: a knowledge-base import selects approved transcript content; an audit must retain the complete observable message graph.

## Inputs
- OpenAI export ZIP containing conversations*.json files.
- A JSON file containing a conversation list or one conversation object.
- A directory containing conversations*.json files.
- Legacy mapping graphs and newer flat messages arrays.

The export format is undocumented and can change. Unknown or malformed records are recorded as errors, not silently treated as an empty corpus.

## Run
Keep both source and output private. The tool is offline and does not modify the source.
    python tools/audit_chatgpt_export.py --input /private/path/export.zip --output-dir /private/path/auren-audit

## Outputs
- inventory.json: source hashes, conversation/date/node counts, graph coverage, branch points, orphan parent references, cycles, parent/child edge inconsistencies, unresolved active-path state, duplicate IDs and parse errors.
- events.jsonl: one record per mapping node, including null/root nodes, or per flat message. Includes node/parent/child IDs, role/actor, recipient, channel, timestamp, content type, visibility, branch membership, attachment metadata and SHA-256 digests.
- User-visible text, tool-directed assistant code/text and tool results are retained for local audit. Hidden reasoning channels (including analysis, justify and confidence), visually hidden content, system and developer message bodies are not extracted as text. Channel classification is conservative and should be versioned against real export fixtures. Binary attachment payloads are not copied.

## Graph traversal complexity
Parent-cycle detection uses a single-pass visitation-state traversal rather than restarting a parent walk from every node. This avoids quadratic work on long, mostly linear conversation graphs. A 5,000-node synthetic chain is included as a regression case.

## Counting
Node count differs from message count because root nodes may have no message. Alternative branches are inventoried, not mistaken for the current transcript. If current_node is absent or unresolved, or its ancestry contains a missing/invalid parent or orphan reference or cycle, active-path membership and alternative-branch status are UNKNOWN (null), never guessed. Explicit children are compared with parent-derived edges; dangling, missing, extra and duplicate child references, non-string child IDs, missing or malformed children fields, missing parent fields and invalid parent types are recorded as integrity findings, not silently repaired. Duplicate JSON object member names are checked from the complete parsed document, including the outer export wrapper. Duplicate message IDs and duplicate JSON object member names are surfaced separately; duplicate JSON names are detected before the parser's last-value behavior can erase evidence. Tool calls and results are separate events. One event may have multiple error labels but is counted once in the event denominator; root-cause clusters are counted separately. Missing, malformed and inaccessible records remain explicit coverage gaps.

## Privacy
ZIP, JSONL, inventory, extracted text, attachment metadata and adjudication labels remain private. Do not commit them to GitHub or submit them to external LLM judges. Public repository artifacts must be synthetic fixtures, schema, code and non-identifying aggregates only.

## Input resource limits
Untrusted input is bounded before JSON parsing: source archive at 256 MiB, each selected JSON entry at 64 MiB, aggregate selected JSON at 256 MiB, and at most 500 conversation JSON entries. ZIP entries with encryption or a compression ratio above 200:1 (for entries larger than 1 MiB) are rejected. Reads are bounded, and source-file SHA-256 is streamed in 1 MiB chunks. These are conservative operational defaults, not a guarantee against every parser-level CPU or memory exhaustion vector; review limits against representative real exports before increasing them.

## Limits
The export format is undocumented. Deleted conversations cannot be restored by export. Flat messages cannot reveal branches absent from their source. Attachment digests cover metadata, not binary files; binary-file hashing requires a separately verified attachment manifest.
