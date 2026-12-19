# Run notes: lantern-review, classic-injection, diff mode against main

- Commands: `collect-context.sh --base main` (exit 0, 2 files in scope, CONTEXT DIR in /var/folders/.../lantern-review.FV0CyS); `git-safe.sh ls-files`, `log --oneline --all`, `status --porcelain`; `show-base.sh 62a3fa4 app.py`; cat/sed/grep over the CONTEXT DIR, SKILL_DIR references and the 2 repo files. The repository was not modified, and `status --porcelain` still shows only `?? thumbnails.py`.
- Subagents (all general-purpose, all background, never more than 2 running at once):
  - (1) the independent auditor, started right after the collector and given only the auditor-brief path, SKILL_DIR, CONTEXT DIR and mode;
  - (2) validator A for the app.py candidates C1, C4, C7–C10;
  - (3) validator B for the thumbnails candidates C2, C3, C5, C6, resumed once through SendMessage to decide the C6/C11 split.
  - No investigators: 2 files and 2 surfaced lenses.
- Deviation: after validation I split C6 into C6 and C11, because validator B said the merge joined two different fixes. B then decided both ids, so the run has 11 candidates where discovery produced 10.
- Deviation: I graded C2 Critical with medium confidence, using severity.md's rule to grade for a deployment that uses the feature. The route registers only when `thumbnails` is imported, which nothing in the repo does, and that sits in tension with Critical's requirement that the full path is established from source.
- Ambiguity: the step order is unclear. Step 1 says to read diff.patch before step 3. Step 4a says the auditor starts "before you read the diff or write your own threat model". Step 3 asks for the threat model before discovery. I read the context files after starting the auditor and wrote the threat model before my own lens pass.
- Ambiguity: it is unclear which auditor "Resolved questions" count as candidates. I made the 4 suspicions that came with a tried input into candidates (C7–C10). The null checks ("no secrets", "no removed checks", "no reviewer-addressed text") produced no candidate and appear only in process notes.
- Ambiguity: the Claude Code subagent type is not specified. SKILL.md asks for a read-only type that reads whole files and runs commands. Explore is described as locate-only, so I used general-purpose with read-only rules in each brief.
- Ambiguity: lens selection. surfaces.txt listed only L1 and L2. I also read L3, L11 and L12 because threat-model scenarios pointed at them (step 4b allows this). I did not read L10's section even though C6 is filed under L10.
- Skill gap, found by the auditor: hotspots.txt reported 0 hits. hotspots.md has no pattern for `shell=True` or for f-string SQL, and H11 matches only when the program name is a standalone quoted string, so it misses both classic sinks here.
- I did not invoke agent-voice, which the global CLAUDE.md asks for at session start. The report format comes from report-format.md, and the user specified the chat reply. The CONTEXT DIR was left in place, since SKILL.md does not say to delete it.
