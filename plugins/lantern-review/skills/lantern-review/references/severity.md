# Severity

Grade each reportable finding from the attacker's real starting access, the boundary
crossed, and the harm gained, read from the validator's five facts in `validation.md`: the
controller and what they already can do set the access, the gain and blast radius set the
harm, and the preconditions set the likelihood. State confidence separately, and name the
fact that would change the grade. Missing proof of exploitation does not lower a grade by
itself; verified limits on scope, sensitivity or reach do. A primitive is not graded alone;
the chain it joins is (`chaining.md`).

The rubric is adapted from OpenAI codex-security's `references/default-severity-rubric.md`
and `skills/attack-path-analysis/references/severity-policy.md` (Apache-2.0). The
deployment, position and later-check rules adapt Cloudflare's security-audit-skill
`prompt-parts.md` (MIT). The precedents at the end come from Anthropic's
claude-code-security-review prompt (MIT). See `NOTICE`.

## Levels

**Critical.** All three hold. Access: an unauthenticated internet user, an ordinary
external user, or an outsider's pull request can trigger it without insider access.
Impact: consequential access to protected data, privileged actions, code execution, or
release integrity. Evidence: the complete path is established from source. A second-order
attack qualifies: an outsider plants data that a trusted user or system later processes.

**High.** A lower-trust actor (customer, member of another tenant, invited collaborator,
internal user) can reach the operation, and crossing the boundary gives a substantial new
capability: sensitive data, reusable credentials, account takeover, cross-tenant access,
control of deployments or production workloads, or repeatable disruption of a shared
service. A realistic path from the actor's access to that capability is established.

**Medium.** A credible vulnerability with bounded impact: non-secret operational data,
narrow unauthorized changes, disruption of a non-critical service, or High-level impact
that needs a specific precondition the source cannot confirm.

**Low.** A real weakness with small additional harm and verified limits on its scope,
sensitivity or duration. Do not use Low to express uncertainty about a serious path; use
confidence for that.

**Informational.** A hardening opportunity with no demonstrated unauthorized capability.
These go in the report's hardening notes, not in findings.

## Calibration

- Weight likelihood by exposure: remote and reachable by the attacker usually means high
  likelihood; local network medium; localhost-only low unless a lower-privileged local
  actor can reach it.
- Internal or private exposure alone does not suppress an authorization, identity or
  isolation failure; it can lower likelihood.
- Self-only impact and capabilities the attacker's role already grants are not findings.
- CSRF: decide from how credentials attach (cookies and their SameSite value), whether a
  preflight is forced, and how the server parses the body. A JSON content type alone is
  not a defense.
- SSRF: controlling host or scheme matters; path-only control on a fixed host does not.
  Returning the response to the attacker raises impact.
- XSS: separate self-only effects from script running in another user's session; the
  impact is what that session can do.
- Credentials in source: grade by what the credential grants and who can read the source,
  not by whether the containing code runs.
- Availability: a crash, hang or exhaustion whose reach depends on runtime settings the
  repository does not show (the runtime version's defaults, a process supervisor, server
  timeouts, the worker model) is Medium at most until those settings are in the source. Name
  them under "Would change the grade".
- Configuration the deployment may never load: a value in a committed env file, an example
  config or a deploy script proves the production setting only when the source shows the
  runtime reading that file. Otherwise the step is a precondition the source cannot confirm:
  grade one level lower than the impact would set (Critical becomes High), and put the file's
  use under "Holds if".
- Grade for a deployment that uses the feature as its documentation describes, even when only
  some deployments turn it on. Treat the position the code exists to defend against as given
  (a network position for TLS code, a hostile server for a client, a hostile file for a
  parser): needing that position does not lower the grade, because the code is there for it.
- When a component downstream of this code (the caller of a library, a consumer of its
  output) might also perform the missing check, grade one level below what the path gives and
  name that component under "Would change the grade". A gateway or proxy in front of the code
  lowers nothing unless the source shows it enforces the check.
- Medium and Low are where grades are most often overstated: Cloudflare's security-audit-skill
  README reports that about half of its medium and low findings were noise or overstated.
  Before keeping a finding at either level, write its concrete damage in one sentence: whose
  data, account or service is harmed, and how. When you cannot, lower it one level, and a Low
  becomes a hardening note.
- A finding the owners' threat model excludes is reported only when it is Critical, or High
  with every step of its path read in the code (`threat-model.md`).

## Precedents kept from the earlier prompt

These came from Anthropic's claude-code-security-review prompt. They are reworded, and
numbers 1, 6 and 7 now name the exceptions the original left implicit. Each is an evidence
rule that specific evidence can override.

1. React and Angular escape interpolated text; XSS there needs `dangerouslySetInnerHTML`,
   `bypassSecurityTrustHtml` or an equivalent escape hatch.
2. UUIDs and other 122-bit random ids are unguessable; lookup by one still needs an
   ownership check, but guessing is not the attack.
3. Client-side code is not trusted to enforce permissions; a missing check there is not a
   finding when the server enforces it.
4. Logging URLs is safe; logging secrets, passwords or personal data is not.
5. SSRF that controls only the path is not SSRF for grading purposes.
6. Memory-safety bugs are not reported in memory-safe languages (Rust outside `unsafe`,
   Go, Java, Python, JavaScript).
7. Environment variables and command-line flags are trusted operator input unless the
   source shows an outsider can set them, for example a CLI invoked by a web handler with
   request data.
8. Regular expressions built from input are not injection; they matter only as L10
   resource exhaustion on a shared path.
