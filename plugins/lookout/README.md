<p align="center">
  <img src="assets/banner.png" alt="lookout: updates, builds, and alerts on Mac and iPhone" width="100%">
</p>

<h1 align="center"><img src="assets/icon-128.png" alt="" width="34" valign="middle" /> lookout</h1>
<p align="center">
  <img alt="Version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-D33C21">
  <img alt="Sending skill: companion feed" src="https://img.shields.io/badge/sending_skill-companion_feed-34373D">
  <img alt="Tools: 15 MCP / 22 CLI" src="https://img.shields.io/badge/surface-15_MCP_%2F_22_CLI-756E60">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-A9A399">
</p>

lookout gives coding agents one clean contract for sending updates, builds, deploys, security alerts, articles, attachments, and Claude usage readings to your **Lookout Mac and iPhone companion app**. It covers all **15 MCP tools**, **3 MCP resources**, and **22 CLI commands and aliases**, plus a deterministic preflight script that checks host reachability, bearer auth, and the live MCP schema without ever printing your secret token.

## Why it exists

Long-running coding agents finish builds, hit approval blockers, and catch security issues while you're away from the terminal. Without a clear contract for the companion app, agents guess HTTP routes, inline bearer tokens into shell histories, fire urgent push alerts for routine progress notes, or stall quietly when the local Mac host isn't listening on port `9473`.

This skill keeps the agent on the sanctioned path: use `lookout-mcp` when the MCP server is registered, fall back to the `lookout` CLI in shell hooks and scripts, verify connectivity before sending, and keep push priority matched to real urgency.

## How it works

```mermaid
flowchart LR
    Agent["Coding Agent or Hook"] --> Preflight["lookout_preflight.py<br/>Check auth, host, MCP schema"]
    Preflight --> MCP["lookout-mcp<br/>15 tools · 3 resources"]
    Preflight --> CLI["lookout CLI<br/>22 commands · JSON / text"]
    MCP --> Host["Mac Host<br/>127.0.0.1:9473 · Bearer Auth"]
    CLI --> Host
    Host --> MacUI["Lookout Mac Feed & Digest"]
    Host --> Relay["Topic Rules & Push Relay"]
    Relay --> Phone["iPhone / iPhone Duo Companion"]
```

An agent using the skill follows four rules:

1. **Pick the right surface.** Use `lookout-mcp` whenever its tools are loaded in the session; use the `lookout` CLI for CI steps, shell hooks, piped stdin bodies, or environments without MCP.
2. **Verify health before guessing.** Run `scripts/lookout_preflight.py` (add `--probe-mcp` to handshake the `lookout-mcp` binary over stdio) so auth or host issues surface with clear exit codes (`0` healthy, `3` missing or rejected token, `4` host unreachable, `5` MCP schema mismatch). The script reports token source names (`flag`, `environment`, `keychain`, `fallbackFile`, `missing`) and never prints the secret value.
3. **Match priority to real attention cost.** Routine status posts and build updates default to `priority: "normal"` and `actionRequired: false`. Reserve `critical` or `urgent` with `actionRequired: true` for security findings, failed production deploys, or genuine human approval blockers.
4. **Respect host limits and built-in topics.** The nine built-in topics (`general`, `agent-updates`, `deploys`, `builds`, `security`, `usage`, `articles`, `mocks`, `feedback`) can't be deleted (the host returns HTTP `409`), uploads top out at 50 MB (HTTP `413`), and missing topics or invalid IDs return structured HTTP `404` or `400` errors.

Note: Lookout's Mac host evaluates topic notification settings, quiet hours, and `needsYouOnly` before forwarding pushes through `lookout-push-relay` to APNs. Raising `priority` in a single request does not bypass the owner's configured push policy on the host.

## What's inside

| Path | Purpose |
|---|---|
| `skills/lookout/SKILL.md` | Core operating rules, transport selection, push policy guidance, auth resolution order, and troubleshooting |
| `skills/lookout/references/mcp-reference.md` | Complete parameter and response schema for all 15 MCP tools and 3 MCP resources |
| `skills/lookout/references/cli-reference.md` | Flags, exit codes, stdin piping, and JSON output examples for all 22 CLI commands and aliases |
| `skills/lookout/references/use-cases.md` | Worked end-to-end recipes for builds, deploys, security alerts, mock attachments, digests, and Claude usage readings |
| `skills/lookout/references/evidence.md` | 17-rule traceability matrix mapping every claim and constraint in the skill back to Lookout's Swift source |
| `skills/lookout/scripts/lookout_preflight.py` | Safe preflight checker, live `lookout-mcp` stdio schema probe, and client config snippet printer (`claude`, `codex`, `cursor`, `antigravity`) |
| `skills/lookout/scripts/test_lookout_skill.py` | Self-test suite (10 tests + 4 negative controls) verifying preflight behaviour and `SKILL.md` parity |

## Install

```text
/plugin marketplace add fledgeling-co/fledgeling-plugins
/plugin install lookout@fledgeling-plugins
```

Once Lookout's Mac app and CLI/MCP binaries (`~/.local/bin/lookout` and `~/.local/bin/lookout-mcp`) are installed, verify the setup without exposing secrets:

```bash
python3 <skill folder>/scripts/lookout_preflight.py --probe-mcp --json
python3 <skill folder>/scripts/lookout_preflight.py --print-mcp-config claude
```

Note: this skill operates the Lookout companion app; it does not install or build the Swift binaries themselves. If the Mac host isn't running yet, pass `--skip-network --probe-mcp` to verify the local MCP binary and token configuration offline.

## Does it actually work?

The scripts and contract checks are tested; the skill's effect on an agent hasn't been measured in a live comparison yet.

I chose script checks, negative controls, and a live binary probe for `0.1.0` rather than a full with-skill against without-skill agent benchmark. What was checked:

- All 10 self-tests in `scripts/test_lookout_skill.py` pass against a local stub HTTP server and mock MCP servers. They cover token precedence, URL checks, secret redaction across stdout and stderr, exit codes `3` and `4`, MCP client config snippets, and `SKILL.md` parity across all 15 tools, 3 resources, 22 CLI commands, and 9 protected topics.
- Breaking 4 safety guards inside the test suite (a leaked token, a dropped MCP tool during stdio probing, a missing CLI command, and an invalid URL scheme) tripped each matching test, so the checks can actually fail.
- Running `lookout_preflight.py --probe-mcp --skip-network --json` against the installed `/Users/lukerhodes/.local/bin/lookout-mcp` binary on this Mac confirmed MCP protocol `2025-03-26`, server version `0.1.0`, all 15 tools, and all 3 resources with nothing missing.

Six evaluation prompts (including three adversarial cases) are written in `evals/evals.json` for a future A/B comparison. [EVALS.md](EVALS.md) holds the full test table, live probe receipt, and caveats.

## Related skills

- [status-update](../status-update/README.md) for rendering living HTML project and portfolio dashboards
- [changelog](../changelog/README.md) for recording plain-English and technical changes in `CHANGELOG.html`
- [armada-sync](../armada-sync/README.md) for keeping the portfolio manifest in sync after shipping work
