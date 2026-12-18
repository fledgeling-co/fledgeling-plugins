# Chaining

Two weaknesses that are each limited can combine: a leaked token plus an endpoint that
trusts it, a prototype pollution plus a check that reads the polluted flag, an open
redirect plus an OAuth flow that sends a code to it. This pass looks for those.

Adapted from OpenAI codex-security's `skills/chain-findings` (Apache-2.0); see `NOTICE`.

## Choose pairs

1. Group the reportable and deferred findings by feature and by the object, credential or
   state they touch.
2. For each finding, name what limited its impact: a missing permission, a missing
   credential, input the attacker could not reach, a check it could not pass.
3. Look for another finding that supplies exactly that: the permission, the credential,
   the input, or a way past the check. It may sit in a different feature or an earlier
   request.

## Verify the chain

Trace the shortest complete path from the original attacker's starting access. At each
handoff, confirm in code that the next step uses the same object, credential or state, in
the same tenant, process and time window, under the options actually configured. Shared
code, similar symptoms or two independent attacks are not a chain.

Try to break it: if fixing one link leaves the same route open, drop that link. Keep a
chain only when it gives the attacker a capability beyond any single finding in it. When
the chain depends on a setting you could not verify, label it conditional and name the
setting.

## Report

For each chain: the finding titles in attack order, one paragraph that starts with the
attacker's access, says what each step supplies to the next, and ends with the combined
impact, the file and line for each handoff, the combined severity (the individual
severities stay as they were), and the single fix that breaks it most cheaply. If nothing
chains, the report omits the section.
