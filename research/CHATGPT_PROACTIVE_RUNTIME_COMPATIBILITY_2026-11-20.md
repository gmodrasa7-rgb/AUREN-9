# ChatGPT Proactive Runtime Compatibility Notes

Checked: 2026-11-20  
Status: RESEARCH NOTE / account entitlement not directly verified  
Parent: PR #22 architecture branch

## 1. Official product capabilities

Sources checked:

- OpenAI Help Center, Scheduled tasks in ChatGPT: https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt
- OpenAI Help Center, Getting started with your dot: https://help.openai.com/en/articles/20001530-getting-started-with-your-dot
- OpenAI Help Center, ChatGPT Work and Codex: https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex

### Scheduled tasks

The current official documentation says scheduled tasks can run one-time or recurring work, monitor changes, and respond to supported events when available. Availability depends on account, app, app version, connected apps, and workspace settings.

The same documentation specifies:

- Free and Go: up to 3 active scheduled tasks.
- Free: one-time or recurring no more than once per day, using flexible scheduling windows.
- Event-triggered tasks are not available to Free or Go.
- Event-triggered Work tasks require an eligible Plus, Pro, Business, Enterprise, or Edu account (and supported connected app / permissions).
- Supported event sources described include Gmail, Slack, and GitHub activity.
- Scheduled tasks do not support GPTs.
- A task created inside a Project cannot access files uploaded to or stored in that Project.
- Background task execution can consume plan usage even when no update is posted.

These are documented plan-level rules, not proof that a particular task, connector, or notification permission is enabled in a specific user's app.

## 2. Dot distinction

The official Dot help article describes a Dot as an always-on agent that can make progress between conversations, use its own cloud computer and connected apps, proactively research / review connected information, form memories, and run scheduled work.

This is a separate product capability from an ordinary chat turn or a custom GPT. The help article alone does not establish that every account has Dot access. Check actual product availability and setup in the user's ChatGPT UI / Help Center before promising continuous background operation.

## 3. Implications for a Free-plan deployment

A realistic baseline for an eligible Free account is:

1. Use the ordinary GPT conversation for interactive reasoning and task execution during active turns.
2. Use a maximum of three scheduled tasks, if available, for the highest-value daily or one-time routines.
3. Do not promise webhook/event-triggered monitoring through ChatGPT Work on Free.
4. Do not assume a custom GPT can run as a scheduled background task.
5. Keep long-term state in an independent user-controlled repository / backup, rather than relying on scheduled-task history as the canonical database.
6. Keep notification permissions enabled only if the user wants push/email delivery.
7. Verify every task's schedule, source access, and latest run in the Scheduled UI.

Potential task allocation (proposal only; do not create without explicit user request):

- Daily state brief: reconcile the most important active goals, blockers, and next action; report only material changes.
- AUREN research pulse: inspect a narrow set of priority research threads and surface only high-quality new evidence / counterevidence.
- Weekly continuity review: compare commitments, completed outcomes, failures, and stale assumptions; propose state updates for approval.

Do not use all three slots automatically. First measure whether each task adds value and whether the user wants the notifications.

## 4. AUREN architecture boundary

ChatGPT scheduled tasks can provide a trigger and model invocation, but should not be treated as the AUREN source of truth.

AUREN still needs:

- canonical state and event ledger;
- stable IDs and idempotency;
- explicit intent expiry / cancellation;
- independent state read-back;
- evidence provenance;
- human approval for consequential actions;
- independent backup and restore testing.

If the scheduler is paused, the app is disconnected, or the task does not run, the canonical AUREN state must remain intact and recoverable.

## 5. Non-claims

- No scheduled task was created or changed as part of this research note.
- The user's Dot entitlement was not verified.
- No event-triggered monitoring was configured.
- No connected app access or notification delivery was tested.
- No claim of continuous GPT awareness is made.
