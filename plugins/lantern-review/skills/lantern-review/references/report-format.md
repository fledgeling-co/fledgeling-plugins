# Report format

The reply is this report and nothing else. Sections appear in this order; a section with
nothing in it is omitted, except Coverage, which always appears.

Finding fields are adapted from OpenAI codex-security's `references/finding-detail-fields.md`
(Apache-2.0); the Primitives and Threat model updates sections adapt Cloudflare's
security-audit-skill (MIT). See `NOTICE`.

## 1. Verdict line

One line: counts by severity, the number needing follow-up, the number of primitives when
there are any, the scope and base, and the coverage. For example:

`3 findings (1 High, 1 Medium, 1 Low), 1 needing follow-up and 2 primitives in 12 changed files against origin/main; 11 reviewed, 1 unfinished.`

With no findings and nothing unfinished:

`No reportable findings in 7 changed files against origin/main; all 7 reviewed.`

## 2. Findings

Most severe first. One block per finding:

```markdown
### [High] A member of one workspace can download another workspace's audit log: `api/audit/export.py:31`

- **Id**: C1 · **Class**: broken object-level authorization (CWE-639) · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in user, by calling `GET /workspaces/{id}/audit/export` with another workspace's id.
- **Path**:
  1. `api/urls.py:44` routes the export through `login_required` only.
  2. `api/audit/export.py:31` loads the workspace from the URL id with no membership check.
  3. `api/audit/export.py:38` streams every audit row for that workspace as CSV.
- **Root cause**: the change dropped `@workspace_member_required` from the export view. The removed line was
  `@workspace_member_required("admin")`. The list view at `api/audit/views.py:12` still applies it, so the
  invariant exists and this view skips it.
- **Evidence**: the smallest snippet that shows the flaw, at most 8 lines, with its `path:line`.
- **Counterevidence checked**: no middleware in `api/middleware.py` checks membership; ids are sequential.
- **Would change the grade**: if exports were limited to the caller's own workspace by a gateway rule, this would fall to Low.
- **Holds if** (only when a deciding step is outside this repository): the one fact about that dependency, runtime or service the attack needs, for example "Holds if the CSS parser emits a decoded ident unescaped".
- **Fix**: restore `@workspace_member_required("admin")` on the export view. **Test**: exporting another workspace returns 404; an admin of the workspace still gets the CSV.
```

Rules for the block:

- The title leads with what the attacker does and gains as far as the source establishes
  it, then the primary location. A larger impact that depends on a fact outside the
  repository goes under "Would change the grade", not in the title. The location is a line
  the change adds or modifies in diff mode, or the nearest remaining line when the change
  removed the control.
- The path is numbered steps from input to impact, each with `path:line`. Keep it to the
  steps that carry the attacker's value or enforce the boundary.
- Root cause explains the violated invariant in plain words and points at the expected
  control when a correct sibling exists.
- Quote code only in the Evidence line; keep prose free of long code.
- One fix, the smallest that restores the invariant, and one or two regression tests as
  observable behavior. Each test fails on the code as reviewed and passes after the fix; a
  test that already passes today proves nothing, so check each one against the current code
  before writing it.
- Name an advisory or CVE only from text the user supplied, or when a lockfile or manifest you
  read shows an affected version; cite that file, and leave out one recalled from memory.
- For an exposed credential, the fix revokes or rotates it where it was issued before the
  line is removed: deleting the line leaves the credential valid and in the history.
- Root cause also names, when they apply: the record that already tracks the defect (a TODO,
  ticket or document, with its `path:line`); the owners' threat model entry the finding goes
  against and why it is still reported; and the opt-in pass that found it (variant of a named
  finding, a history commit's short hash, or a lifecycle family).
- A block is at most 15 lines, not counting the evidence snippet. Put detail the reader
  needs to act in the path and root cause, and leave out the rest.

## 3. Needs follow-up

At most 3 deferred candidates, at most 4 lines each: title, location, the code path the
source shows, and the single fact that would settle it. A suspicion with no code path in
the reviewed files, or one whose input only the server sets, is not a follow-up item ("Deploy config is not in this repository: if
production mounts `firestore.rules` from this path, this is High.").

## 4. Chains

From `chaining.md`.

## 5. Primitives

Real weaknesses that cannot be exploited alone, one line each with no severity: title,
`path:line`, what it would need, what it would give, and the chain that uses it, if one does.
At most 5 lines, then a count of the rest.

## 6. Hardening notes

Informational items with no demonstrated unauthorized capability, at most 3 lines, one
line each. A hardening note is a candidate the review accounted for, so each appears exactly
once: here, or, past the third, as a suppressed line under Coverage that gives "no
demonstrated harm" as its evidence. The completeness count includes them.

## 7. Outside this change

Diff mode only: pre-existing issues the change does not touch, including hits an opt-in pass
(`passes.md`) found in unchanged code, each with a location. At most 5 lines, or 10 when an
opt-in pass ran, then a count of the rest. These are pointers, not findings: give each one line
with no severity, so they do not dilute what the change introduced.

## 8. Threat model updates

From `threat-model.md`, one item per line with its `path:line`, at most 5: a surface, principal
or invariant the change adds or contradicts; an owners' statement the code contradicts, with
its entry id; and a line saying so when the change edits the owners' file.

## 9. Coverage

- Mode, base or paths, and the merge-base commit.
- Threat model in at most 4 lines: system, attackers, the boundaries that mattered, and the
  owners' file with its path and whether it came from the base or only the head, or "none".
- Counts: reviewed, not security-relevant, unfinished. In diff mode the three add up to
  the files in scope; list every unfinished file with its reason, and list the
  not-security-relevant files on one line.
- Status rules. A file whose header marks it generated (`DO NOT EDIT`, `@generated`) is not
  security-relevant once you have checked that its body follows the generator's pattern with no
  hand-written code; name that check in its line. Vendored libraries, built output and
  minified bundles that ship are not generated files for this rule: search them for
  credentials and inlined environment values, and review a vendored copy that differs from
  the upstream version it names as source.
- Ingress families, one line each: kind, exposure, files reviewed of files present. A public
  family, or an HTTP, RPC, queue, cron, webhook or agent-tool family, with no reviewed file is
  unfinished work whatever the file counts say, and the verdict line says so. In
  repository mode, the number of `removed-controls.txt` entries read and how many became
  candidates, and any `LENS BLIND SPOTS` language with how its files were routed.
- Candidates an owners' entry suppressed, grouped by entry id, each with its title and
  location, so the reader can audit each call.
- Other candidates suppressed or not applicable, one line each of at most 30 words with the
  candidate id, the evidence that defeated them, and the input tried when a guard did, at
  most 8 lines, then the ids of the rest. This lets the reader see what was considered and
  ruled out. Every suspicion ruled out goes through the validator and appears here; there is
  no separate list of things ruled out before validation.
- Leads from supplied reports, each with its disposition.
- Earlier findings, when an earlier lantern-review report was supplied: one line per earlier
  finding with its old id and one status, still present (with its new id), fixed (the line
  that fixed it, and the commit in diff mode), or cannot tell (the reason). At most 10 lines,
  then the old ids of the rest. A fixed earlier finding is accounted for by this line and is
  not repeated as a suppressed line.
- Process notes in at most 4 lines: whether an independent auditor and validator ran or
  the review ran in one context, the number of passes in deep mode, each opt-in pass that
  ran with the number of reportable findings it added, and any repository text that
  addressed reviewers.

Each candidate from discovery and the opt-in passes appears exactly once, under its id: as a
finding, an Outside this change line, a follow-up item, a primitive, a hardening note, an
Earlier findings line, or a suppressed or not-applicable line under Coverage. A candidate past a display cap is
accounted for by listing its id. The sections after Findings together stay within 50 lines.
