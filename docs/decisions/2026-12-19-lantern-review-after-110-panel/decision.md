# Decision: lantern-review's next change after 1.1.0

Question: Which change should lantern-review make next to resolve the precision-versus-breadth split its 1.1.0 evals found, and which further changes from the three source repositories should it take?

Options:
- A. Keep 1.1.0's precision: no change to dispositions or grading. Accept the breadth losses as the price of fewer speculative findings on fixed code.
- B. Conditional findings: a candidate whose deciding step is in code the reviewer cannot read (a dependency such as Crass, a runtime, core code outside the repository) is reported as a finding at medium confidence with a one-sentence 'holds if' naming that step, instead of being demoted to a primitive, suppressed or a hardening note. This adapts Cloudflare's CONDITIONAL rule (prompt-parts.md).
- C. Two tiers in the report: validated findings stay as now, plus a capped, ungraded 'Plausible, unconfirmed' section (at most 5 lines) listing candidates the validator could neither confirm nor refute, each with the step that would settle it. Breadth stays visible without being graded or counted as findings.
- D. Repeat discovery by default: for a change over a size threshold, run two independent auditors and union their candidates before validation (Cloudflare measured that one run finds about half of what repeated runs find). Breadth through repetition, at roughly 1.5 to 2 times the review time.

Constraints:
- Read-only and offline; runs no project code; never fetches URLs (SKILL.md ground rules 1-2, /Volumes/LLMs/Dev/fledgeling-plugins/plugins/lantern-review/skills/lantern-review/SKILL.md).
- Runs in Claude Code, Codex, Antigravity, Grok and Muse (SKILL.md frontmatter).
- Subagent caps: at most five running at once (SKILL.md "Delegation limits"); the owner's harness caps nested subagents at 15.
- SKILL.md stays under about 300 lines, depth in references (improve-skill pipeline rule).
- No network advisory queries (OSV), by the owner's approved take/leave list for 1.1.0 (conversation).
- Owner's request, in conversation: "use decision-panel to review all 3 repos along with the skill and iterate on any changes that are suggested while conferring between the models".

Evidence: /Volumes/LLMs/Dev/fledgeling-plugins/plugins/lantern-review/evals/EVALS.md (1.1.0 section), the loofah and MCP ruby-sdk report pairs and the judges' raw reasons under /Volumes/LLMs/Dev/fledgeling-plugins/plugins/lantern-review/evals/results-2026-12-19/.
