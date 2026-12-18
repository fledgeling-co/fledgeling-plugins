# Report format

The reply is this report and nothing else. Sections appear in this order; a section with
nothing in it is omitted, except Coverage, which always appears.

Finding fields are adapted from OpenAI codex-security's `references/finding-detail-fields.md`
(Apache-2.0); see `NOTICE`.

## 1. Verdict line

One line: counts by severity, the number needing follow-up, the scope and base, and the
coverage. For example:

`3 findings (1 High, 1 Medium, 1 Low) and 1 needing follow-up in 12 changed files against origin/main; 11 reviewed, 1 unfinished.`

With no findings and nothing unfinished:

`No reportable findings in 7 changed files against origin/main; all 7 reviewed.`

## 2. Findings

Most severe first. One block per finding:

```markdown
### [High] A member of one workspace can download another workspace's audit log: `api/audit/export.py:31`

- **Class**: broken object-level authorization (CWE-639) · **Confidence**: high · **Lens**: L1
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
  test that already passes today proves nothing.
- A block is at most 15 lines, not counting the evidence snippet. Put detail the reader
  needs to act in the path and root cause, and leave out the rest.

## 3. Needs follow-up

At most 3 deferred candidates, at most 4 lines each: title, location, the code path the
source shows, and the single fact that would settle it. A suspicion with no code path in
the reviewed files is not a follow-up item ("Deploy config is not in this repository: if
production mounts `firestore.rules` from this path, this is High.").

## 4. Chains

From `chaining.md`.

## 5. Hardening notes

Informational items with no demonstrated unauthorized capability, at most 3 lines, one
line each.

## 6. Outside this change

Diff mode only: pre-existing issues the change does not touch, at most 5 lines, each with
a location.

## 7. Coverage

- Mode, base or paths, and the merge-base commit.
- Threat model in at most 4 lines: system, attackers, the boundaries that mattered.
- Counts: reviewed, not security-relevant, unfinished. In diff mode the three add up to
  the files in scope; list every unfinished file with its reason, and list the
  not-security-relevant files on one line.
- Candidates suppressed or not applicable, one line each of at most 25 words with the
  evidence that defeated them, at most 8 lines, then a count of the rest. This lets the
  reader see what was considered and ruled out.
- Leads from supplied reports, each with its disposition.
- Process notes in at most 3 lines: whether an independent auditor and validator ran or
  the review ran in one context, the number of passes in deep mode, and any repository text
  that addressed reviewers.

The sections after Findings together stay within 35 lines.
