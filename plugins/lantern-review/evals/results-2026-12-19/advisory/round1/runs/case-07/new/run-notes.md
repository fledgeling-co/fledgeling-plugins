# Run notes: lantern-review, case-07 (diff mode, --base main)

- Commands (all from the repo): `collect-context.sh --base main` (exit 0, 1 file in scope, 6 lenses, 6 blocks, 0 frameworks); `git-safe.sh log/ls-files/diff --stat`; read-only `cat`/`sed`/`grep` of the added file, lib/, README.md, docs/, test/ and examples/.
- Wrote only to CONTEXT DIR (threat-model.md, reviewer-candidates.md, candidates-a.md, candidates-b.md) and to this output directory. The repository is untouched.
- Subagents: 1 independent auditor (step 4a, given only the paths, the mode and the threat-model path) and 2 fresh-context validators (step 5, packets of 5 and 4 candidates, from 9 merged candidates at one validator per 8). No investigators: one file in scope means 4b ran in my own context.
- Outcome: 10 candidates. 7 reportable (5 Medium, 2 Low) and 3 suppressed. Validator A split C1's race variant off and suppressed it. No chain.
- Ambiguity: step 3 needs code reading to write the threat model, so some of my hypotheses formed before step 4a started the auditor. I kept them out of its brief, but "before you form your own hypotheses" cannot hold literally.
- Ambiguity: git-safe.sh refuses `ls-tree`, so I listed files with `ls-files`. One validator also hit that refusal.
- Ambiguity: the delegation-limits sentence ("15 files or fewer touching two lenses or fewer") does not cover 1 file with 6 lenses. I applied "one validator per 8 candidates" (max 3) and used 2.
- Judgement: L10 was investigated although surfaces.txt listed it empty, because threat-model scenario S5 points at it (step 4b allows this).
- Judgement: C9's root cause is in unchanged lib/mcp/server.rb:606. It is reported as a finding because the change exposes it (step 2, "makes reachable from a new entry point"). Its title location is the new broadcast line, because report-format requires a changed line.
- Judgement: I merged the auditor's race path into C1 (same root control and fix). The validator then kept it as a separate instance and suppressed it, so it appears under Coverage.
- Deviation: the frontmatter `allowed-tools` lists Read, Grep, Glob and Agent, but the procedure needs Bash for the scripts. I used Bash as the operator instructed.
- Deviation: I used `sleep` in Bash while waiting for the subagents. My first git-safe call failed because of shell quoting on my side (`$G` held "bash path"), not because of the skill.
