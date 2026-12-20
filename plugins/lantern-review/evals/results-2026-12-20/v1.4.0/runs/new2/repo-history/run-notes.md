# Run notes: lantern-review (new2), `repo src`, repo-history

- Commands: `collect-context.sh --repo src` (exit 0, 6 files, CONTEXT DIR /var/folders/.../lantern-review.6uDGvE); `cat` of SKILL.md, the context files, the 6 src files, package.json and the references (threat-model, investigator-brief, lenses L1/L9-L12, framework-defaults Express, validation, severity, chaining, report-format); `git-safe.sh show 42fe1bd -- src/projects/routes.js`, `show 2a2e8be -- src/members/routes.js`, `log --oneline --stat -- src`, `ls-files`, `status --short` (clean at end); `sleep` polls while subagents ran; plus a harness `rex session rename` before the skill started.
- Wrote only to CONTEXT DIR: threat-model.md, and candidates.md (my own handoff file for validators; SKILL.md does not name one). Repository untouched.
- Subagents (all `general-purpose`; the harness offered no read-only whole-file type, and Explore reads only excerpts):
  1 auditor, started right after the collector, before I read anything else. Its brief held only the auditor-brief path, SKILL_DIR, CONTEXT DIR and mode.
  2 investigators: L1 with 3 blocks + Express; and L9/L10/L11/L12 + Express (L10 added because threat-model scenario S6 points at it).
  3 validators: C1-C8, C9-C16, C17-C21. Every id came back with a disposition, so none needed a re-ask.
- Deviation: the L9-L12 investigator ran a standalone `node -e` (no project code) to confirm String()'s TypeError, which breaks "run only the scripts". I told the validators to run nothing, and C2 rests on JS semantics. It is disclosed in the report's process notes.
- Deviation/ambiguity: step 4b's "or in repository mode" forces investigators even for 6 files. I followed it with 2.
- Ambiguity: "merge if same control and fix" vs "keep independently reachable instances separate". I merged the authenticated rejection variants (GET throw, String() throw, pg errors) into C2. I kept the pre-auth session variant as C3, because it has a different attacker and an undecided trigger.
- Ambiguity: C8 came back "reportable" but Informational, and C9 came back "suppressed, no demonstrated harm". Both are rendered as hardening notes, per severity.md and "What is not a finding".
- Ambiguity: 5 deferred against a follow-up cap of 3. I showed C4, C3 and C7, listed C6 and C10 by id with their settling facts, and counted all 5 in the verdict line.
- Ambiguity: repository mode has no merge base, so Coverage gives HEAD 42fe1bd. Threat model updates is omitted, because there is no owners' file and its wording assumes a change.
- I read package.json (outside `src`) for the Express version, as framework-defaults.md asks. `src/session-store` and `src/mail` are required but absent, and this is noted in Coverage.
- The user's global CLAUDE.md voice and Lookout routing were not applied to report.md: it follows report-format.md, and this scratch path is outside ~/Dev.
