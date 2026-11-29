# Evidence

Every rule in `SKILL.md` and `references/xcode-agents.md` traces to one of
these. "Measured here" is the reference Mac (Xcode 27.2, build 27B52; iOS 26.5,
27.0 and 27.1 runtimes) on 29 Nov 2026.

## Sources

| Source | What it supplied |
| --- | --- |
| sim-guard, <https://github.com/annayal-consumerxai/sim-guard> (MIT), read in full at commit `9c2e311` | The pool, `preflight`, `acquire`, `release`; the booted cap (2) and 25% memory floor; "one agent per sim"; "sims carry no owner tag, so ask the user if unsure"; release uninstalls user apps, resets the keychain and shuts down; do not `simctl erase` a slimmed device; the orchestrator audits between waves; simslim flags `on --except store,web --preserve-boot-state`, `verify`, `boot`, `shutdown`; stock device about 3.5 GB and 130+ processes, slim 382 MB and 57 (its author's M5 Pro) |
| The disk-space guide supplied on 29 Nov 2026 | Never touch a booted simulator; erase rather than delete a device a project uses by name; the wallpaper snapshot cache path and that it regenerates (seen on iOS 27.2); MobileAsset re-downloads (about 1.6 GB); each used device takes 2 to 8 GB; one named device per project; `-derivedDataPath DerivedData.noindex`; delete temporary simulators when the task ends; rescan right before deleting; leave anything used in the last day |
| Apple, *Giving external agents access to Xcode* | Intelligence > Model Context Protocol > "Allow External Agents to Use Xcode Tools"; `claude mcp add --transport stdio xcode -- xcrun mcpbridge`; `codex mcp add xcode -- xcrun mcpbridge`; verify with `mcp list`; open the project first; Xcode alerts on connect; hints in `AGENTS.md` / `CLAUDE.md` |
| Apple, *Extending and customizing agents* | Allowed Commands and Allowed Tools under Permissions; built-in skills and slash commands; config folders under `~/Library/Developer/Xcode/CodingAssistant` (`ClaudeAgentConfig`, `codex`, `gemini`) that affect only agents launched in Xcode; plug-ins via the Plug-ins row |
| RocketSim Agent Skill, <https://github.com/AvdLee/RocketSim-Agent-Skill> (README and the `rocketsim-setup` bridge skill; all rights reserved, so summarised rather than copied) | The skill and CLI ship inside the app and stay version-matched; install from Settings > CLI & Agent; the bridge skill for `npx skills`; RocketSim does not build, install or launch apps; the bundled skill (read locally) selects the single booted simulator and needs `--udid` when several are booted |

| simyard-mcp, <https://github.com/fledgeling-co/simyard-mcp> (MIT), 0.1.0 | The queue: time-boxed turns, check-in TTLs, the long-poll wait, `turn_over`, one simulator per agent and one agent per simulator as SQLite unique indexes; shares this skill's pool file and leases. Its tests: 16 pass, including 20 agents on one queue file; one real-simulator run passed |

## Measured here

| Measurement | Value | Used for |
| --- | --- | --- |
| Simulators on the Mac | 42 devices, 171.8 GB of device data (simctl `dataPathSize`) | The case for a pool of 8 and for `retire` |
| Booted devices and memory | 5 booted at 8.6 to 11.3 GB footprint each; about 250 processes under each `launchd_sim` | The booted cap; `status --memory` |
| Summed RSS against footprint, one device | 27.6 GB against 10.8 GB | Memory read with `footprint`, not RSS |
| Wallpaper snapshot cache | 38.9 GB across 42 devices; 17.5 to 18.9 GB on shut-down devices unused for a day | `release` and `tidy` clear it |
| DerivedData | 342 folders, 261 for one project | `-derivedDataPath DerivedData.noindex` |
| Newest runtime overall | iOS 27.1 supported only iPhone Duo | `init` picks the newest runtime that supports each type |
| Retire's name search | One grep per device name over ~/Dev and ~/DevEx hit its timeout for every device; one batched grep was still running at 10 minutes; ripgrep took 10 s for 59 devices. Searching docs and evidence JSON kept 28 idle devices nothing boots; launch files only kept 3 | `references_many` batches the names, prefers ripgrep, and searches only launch files |
| Transient "unavailable" | Within an hour the iOS 27.1 image was re-registered and unmounted while `simctl runtime list` showed it Ready; its 16 devices read "runtime profile not found using System match policy" | Never `simctl delete unavailable`; `tidy` deletes only devices whose runtime has no image |
| Xcode bridge and config | `mcpbridge` in Xcode 27.2's developer directory; `CodingAssistant/ClaudeAgentConfig/skills`, `codex`, an empty `mcp-servers.json` | `references/xcode-agents.md` |
| RocketSim | App at `/Applications/RocketSim.app`, CLI at `/opt/homebrew/bin/rocketsim` | Routing UI driving to RocketSim |

## Decisions made with the user, 29 Nov 2026

- **8 on the Mac, shared**: the pool is the only set of simulators, and its
  size (8) is also the most that can run at once. Chosen over 8 running at once
  with per-project devices.
- **Script checks only**: no with-skill and without-skill comparison was run;
  `EVALS.md` says so.
- **Name**: simyard.

## Decided without the user

- The 25% memory floor stays at sim-guard's value.
- simslim is used when installed and offered once otherwise, never installed by
  the skill.
- The default pool is 6 iPhone and 2 iPad, on the reading that most iOS work is
  phone-first; `--spec` changes it.
- No paid research panel: Dossier was unreachable in the session (its MCP router
  returned 404), and the user supplied the primary sources, each read in full.
