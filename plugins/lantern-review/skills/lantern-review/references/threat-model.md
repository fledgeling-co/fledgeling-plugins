# Threat model

Write the model before hunting, because whether an operation is a vulnerability or a
feature depends on who is allowed to do it. An admin deleting any record is a feature; a
customer doing it is a finding. Without the model, reviewers misread one as the other in
both directions.

Adapted from OpenAI codex-security's `references/threat-model.md` (Apache-2.0); see `NOTICE`.

## What to establish

Read the entry points, the code that enforces controls, the deployment and config files,
and the `SECURITY.md` chain. Cite a file and line for every fact the code establishes, and
label everything else as an assumption.

| Field | Content |
| --- | --- |
| System | What it is, its components, and how it is deployed: hosted service, library, CLI, desktop app, agent skill, CI pipeline. |
| Attackers | Each realistic attacker and what they start with: anonymous internet user, signed-in customer, member of another tenant, invited collaborator, pull-request author from a fork, a model reading attacker-written text. |
| Assets | Data, identities, credentials, money, build and release integrity, the host the code runs on. |
| Entry points | Routes, RPC handlers, message consumers, CLI arguments, file and archive parsers, webhooks, CI triggers, and files a model or tool reads. |
| Trust boundaries | Where data or authority crosses between actors, and the component that enforces each one, with its file and line. |
| Invariants | Properties that must hold, such as "a document is readable only by members of its workspace", "a fork's pull request never sees deploy secrets", "fetched text never chooses a shell command". |
| Assumptions | Deployment facts you could not verify from source, and any gap between what docs promise and what the code does. |

## How to establish it

- Follow two or three representative inputs from their entry point to the operation they
  control, rather than listing every file.
- For a library, separate the protections it applies by default from the ones its callers
  must turn on.
- Check config that changes a boundary: route middleware lists, framework matchers, rules
  files, IAM and bucket policies, CORS, cookie settings, CI triggers and permissions. A
  directory name or a comment is not proof of isolation.
- Do not invent exposure. A deployment claim (public internet, multi-tenant) needs a file
  that shows it or goes under Assumptions. Equally, do not assume an internal service is
  safe because it is internal: a lower-privileged actor reaching it still crosses a
  boundary.
- Stop when the important boundaries and their enforcement points are clear. The model
  directs the review; it is not itself coverage.

## Scenarios

For each important boundary, write one line: attacker, the input or state they control,
the entry point, the control that should stop them, and what they gain if it fails. These
are hypotheses for step 4. Each one ends the review as a finding, a suppressed candidate
with its counterevidence, or a coverage note.
