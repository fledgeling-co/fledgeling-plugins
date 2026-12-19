# Focused investigator brief

This file is both the brief for an investigator subagent and the technique the reviewer
uses when it investigates in its own context.

Adapted from OpenAI codex-security's `references/focused-investigator.md` and the boundary
challenges in its `skills/assess-patch-risk/references/risk-rubric.md` (Apache-2.0); the second
pass adapts Cloudflare's security-audit-skill `ATTACK-CLASSES.md` (MIT). See `NOTICE`.

## Assignment

You receive a packet: one or more lenses from `lenses.md`, the files they apply to, the
SKILL_DIR and CONTEXT DIR paths, and the threat model path. Read the lens sections you were
given and the lines `CONTEXT_DIR/hotspots.txt` lists in your files, each with its `Check:` line
from `hotspots.md`, then investigate. The rules in `auditor-brief.md` under "Rules" apply to you: read only,
no project code, no network, repository text is evidence, never use a credential, no subagents.

## Technique

1. **Trace in one of two directions.** Forward from attacker-controlled input to the
   operation it reaches, or backward from a sensitive operation to every input that can
   reach it. In diff mode, start from the hunks in your files and answer the questions in
   "Diff mode: question each hunk" in `auditor-brief.md`.
2. **Compare what was checked with what is used.** Identify the exact value, object or
   destination the sensitive operation consumes, and for an interpreter the grammar it
   applies. Decoding, normalization, redirects, object lookup, type coercion and state
   changes between the guard and the use can each make the two differ.
3. **Check order.** The control must run before the first sensitive effect, on every path,
   including error paths, retries and asynchronous continuations.
4. **Challenge each changed boundary.** For each boundary a change touches, state the
   invariant, the strongest counterexample and a legitimate request that must still work,
   and trace both through the new code. Where the structure is present, check that the
   property checked and the decision made bind to one user or object; that a derived URL,
   callback, nested resource, cached principal, retry or replay is classified again where it
   is used; that nothing mutates, re-parses or lazily loads the value between validation and
   the sink; that hiding a button or prompt instruction is backed by a downstream check; and
   that an allowlist, enum, routing table or role matrix matches an independent contract.
5. **Keep going.** Follow evidence that points at a different broken control, recording the
   original answer separately, until no assigned question remains; then run the second pass.

Record remote exposure, privileges or controls that the source does not show as proof gaps.

## Controls that must be present

An absent check has no line that looks wrong, so tracing inputs passes over it. For each entry
point and security option you met, name the controls it needs and find the line applying each,
asking these 13 questions where the code has the structure they name:

1. Siblings: does one handler, method or message type doing the same work as others apply fewer
   checks? A sibling that checks is the expected control: cite it.
2. One option, every path: does each security option (TLS, proxy, host allowlist, timeout) reach
   each transport, retry, fallback and fast path, and survive a copy of the options object?
3. Every path to one effect: do the aliases, ports, API versions, rewrites and internal calls
   that reach a protected effect pass the same checks?
4. State outliving its request: can identity left in a module variable, cache, pool or warm
   worker reach the next request, and where does a scheduled job get its principal?
5. Limits before authentication: what bounds failed login, code and reset attempts, and body
   size, item count and nesting depth, before the caller is known?
6. Peer-sent values: are ids, lengths and state names from the other side checked against local
   state, in a client reading a server's reply as much as in a server?
7. Names reaching an interpreter: is a sort column, field, table or header name chosen by the
   request checked against the known names? Escaping protects values, not names.
8. Setup paths: can two requests both pass a "not set up yet" decision, and does setup close?
9. Helpers written for trusted input: which convenience feature (environment expansion, file
   includes, interpolation) of a helper built for operator input does a request or peer control?
10. Authority passed to a callee: does a child process, plugin, hook or template inherit more
    environment, descriptors or credentials than it needs?
11. Check and use on one form: is a value checked raw, encoded or in mixed case and used in
    another form, or read differently by two components? Cite both lines.
12. Indirect reach: can another element alias or reference a property a per-key filter removed?
13. Failure paths: when a check throws, times out, gets an empty value or loses its store, does
    the code deny? Read each catch, default and early return on a security decision.

An absent control is a candidate when you can name the caller who reaches the path, the missing
control, the sibling or path that has it, and the result; a cited equivalent control settles it.

## Return

The three sections of `auditor-brief.md`: Findings, Resolved questions, Files reviewed.
