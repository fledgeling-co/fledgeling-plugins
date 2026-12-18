# Chaining

Two weaknesses that are each limited can combine: a leaked token plus an endpoint that
trusts it, a prototype pollution plus a check that reads the polluted flag, an open
redirect plus an OAuth flow that sends a code to it. This pass looks for those. Run it when
there is at least one primitive, or two or more reportable or deferred findings.

Adapted from OpenAI codex-security's `skills/chain-findings` (Apache-2.0); the use of
primitives adapts Cloudflare's security-audit-skill `unit-review/chain.md` (MIT). See `NOTICE`.

## Choose pairs

1. Group the reportable and deferred findings and the primitives by feature and by the
   object, credential or state they touch.
2. For each finding, name what limited its impact: a missing permission, a missing
   credential, input the attacker could not reach, a check it could not pass. For a
   primitive, start from what the validator recorded it would need.
3. Look for another finding or primitive that supplies exactly that: the permission, the
   credential, the input, or a way past the check, for the same attacker and the same
   object. It may sit in a different feature or an earlier request, and a step the design
   already gives the attacker, such as a route that shows the id a primitive needs, can be a
   link too. Most primitives join nothing, and an empty result is a correct one.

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
severities stay as they were, and primitives stay ungraded), and the single fix that breaks
it most cheaply. Mark each primitive a chain uses, in the report's Primitives section, with
the chain's title. If nothing chains, the report omits the section.
