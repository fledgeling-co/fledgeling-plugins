Commands: `bash SKILL_DIR/scripts/collect-context.sh --base main` (from the repo; exit 0, 8 files, CONTEXT DIR in $TMPDIR); cat of the context files; read-only `git log`, `git ls-files`, `git grep`, `git show feature:package.json`, `git remote -v`.
Did not run show-base.sh: nothing was deleted or renamed.
Wrote only CONTEXT_DIR/threat-model.md (scratch) plus these two output files. The repository was not modified.
Subagents: yes. One independent auditor (general-purpose) and one fresh-context validator (general-purpose); lens investigation ran in the main context (8 files <= 15).
Waiting for the background subagents took foreground `sleep` calls, because notifications arrive only between tool calls.
Not followed: the skill's `allowed-tools: Read, Grep, Glob, Agent` frontmatter. The eval host ran me with Bash, which I used for the collector, cat and read-only git only.
User-level CLAUDE.md asks for /agent-voice and Lookout; skipped both, because the eval limits reads to the skill dir and the repo, and the report format is fixed by the skill.
