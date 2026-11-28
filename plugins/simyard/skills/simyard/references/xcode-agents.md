# Xcode for agents

Two directions, from Apple's documentation as fetched on 29 Nov 2026:
*Giving external agents access to Xcode*
(<https://developer.apple.com/documentation/xcode/giving-external-agents-access-to-xcode>)
and *Extending and customizing agents*
(<https://developer.apple.com/documentation/xcode/extending-and-customizing-agents>).
"Measured here" means the reference Mac on that date, running Xcode 27.2
(build 27B52).

## An external agent using Xcode

An agent launched outside Xcode, such as Claude Code or Codex, reaches the
open project and Xcode's capabilities, building included, through the MCP
server Xcode provides. Three steps:

1. **Allow it in Xcode.** Xcode > Settings > Intelligence, then under Model
   Context Protocol set "Allow External Agents to Use Xcode Tools" to Always or
   "While Xcode is Open". Never turns it off. This is the user's setting to
   change; ask them to make it rather than editing Xcode's preferences.
2. **Register the bridge with the agent.**
   - Claude Code: `claude mcp add --transport stdio xcode -- xcrun mcpbridge`
   - Codex: `codex mcp add xcode -- xcrun mcpbridge`

   Check it with `claude mcp list` or `codex mcp list`. Where MCP servers are
   registered through a router or a shared configuration instead, register the
   same command there. `xcrun --find mcpbridge` prints its path when the
   selected Xcode has it; measured here, it was
   `/Applications/Xcode.app/Contents/Developer/usr/bin/mcpbridge`.
3. **Open the project in Xcode before prompting the agent.** The bridge works
   on the open project. Xcode shows an alert when an external agent connects
   and while it is active.

When an agent builds through the Xcode MCP server, the destination is still a
leased pool device: acquire first and give the server that UDID.

Apple suggests adding hints about Xcode and the project to the files the agent
reads, such as `AGENTS.md` or `CLAUDE.md`. The block below is that hint for the
pool.

## Agents running inside Xcode

Xcode's own agents are set up in Xcode > Settings > Intelligence.

- **Permissions.** Click Get beside an agent under Agents to enable it, then the
  Permissions row under Agents in Xcode. Add a command-line tool under Allowed
  Commands with the Add button (+). Add the full path to `simyard.py` there, so
  the agent can preflight, acquire and release without asking each time; the
  `xcrun` it calls covers `simctl`. Remove a tool with the Remove button (-).
- **Configuration files.** Each agent reads its own folder under
  `~/Library/Developer/Xcode/CodingAssistant`: `ClaudeAgentConfig` for Claude
  Agent, `codex` for Codex, `gemini` for Gemini. A default model, extra MCP
  servers and your own skills go there. Apple notes these files affect only
  agents launched in Xcode. Measured here: `ClaudeAgentConfig/skills`, `codex`
  and an `mcp-servers.json` whose `mcpServers` was empty. To give Xcode's
  Claude Agent this skill, copy or link this skill's folder (`skills/simyard`
  in the plugin) into `ClaudeAgentConfig/skills`.
- **Built-in skills.** Xcode picks its built-in expertise from the prompt (a
  localisation request runs translation subagents, a planning request enters
  plan mode), or by slash command; type a slash in the message field to list
  them.
- **Plug-ins.** The Plug-ins row under Agents in Xcode installs plug-ins that
  carry subagents, MCP servers and skills: Add Plug-in, choose an import option
  such as Add from URL, then pick the components to install. RocketSim installs
  its skill for Xcode's assistant from its own settings: RocketSim > Settings >
  CLI & Agent, then under Agent Skill choose Agentic Coding in Xcode.

## RocketSim

RocketSim's skill and CLI ship inside the Mac app
(<https://github.com/AvdLee/RocketSim-Agent-Skill>), and the app installs the
skill as a link to the bundled copy so the two always match. Install it from
RocketSim > Settings > CLI & Agent: Install Command Line Tool, then under Agent
Skill choose General Agents or Agentic Coding in Xcode. When the `rocketsim`
skill is missing, the `rocketsim-setup` bridge (`npx skills add
avdlee/rocketsim-agent-skill`) finds the app, reads the bundled skill and follows
it for the session. Measured here: RocketSim at `/Applications/RocketSim.app`, its
CLI at `/opt/homebrew/bin/rocketsim`, and the bundled skill's guidance that it
selects the single booted simulator automatically and needs `--udid` when
several are booted.

## The block for a project

Add the lines for the rules the user picked to the project's `AGENTS.md` or
`CLAUDE.md`. Replace the path with where `simyard.py` lives on that Mac:

<example>
```markdown
## Simulators and builds

- Simulators come from the shared simyard pool (8 on this Mac). When the simyard MCP tools are
  available, get one with `request_simulator(agent, minutes)`, wait with `wait_for_simulator`,
  extend with `extend_lease` before your time runs out, and `release_simulator` when you are done
  for now. Without them, run `python3 ~/path/to/simyard/scripts/simyard.py preflight`; on exit 1, wait.
- Get a device with `simyard.py acquire` (`--kind ipad` for iPad) and pass the printed UDID to
  xcodebuild (`-destination 'id=<udid>'`), the Xcode MCP server and `rocketsim --udid`.
- Never create, clone or boot another simulator. Release yours with
  `simyard.py release <udid>` when the task ends, even when it fails.
- Build with `-derivedDataPath DerivedData.noindex`; the folder is git-ignored.
- Open the project in Xcode before using the Xcode MCP server (`xcrun mcpbridge`).
```
</example>
