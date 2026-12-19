5 findings (1 Critical, 2 High, 2 Medium) and 1 primitive in 2 changed files against main; all 2 reviewed.

### [Critical] C1 · A fork pull request runs its own code inside the `pull_request_target` job that holds `VERCEL_TOKEN` and a PR-write token: `.github/workflows/preview.yml:15`

- **Class**: untrusted code checked out and run in a privileged workflow (CWE-829) · **Confidence**: high · **Lens**: L6
- **Attacker**: any GitHub user who opens or pushes to a fork pull request; they control the whole head tree, including `package.json` scripts and a lockfile they add.
- **Path**:
  1. `.github/workflows/preview.yml:3` runs the job on `pull_request_target`, in the base repository's context with its secrets, for fork pull requests too.
  2. `preview.yml:14` checks out the PR head SHA. Checkout's default `persist-credentials` writes the job token into `.git/config`.
  3. `preview.yml:15` runs `npm ci && npm run build` from the PR's files, so its install and build scripts run on the runner.
  4. `preview.yml:16-18` then runs `npx vercel` with `VERCEL_TOKEN`. PR code reaches the token through a `vercel` binary it installed or a `$GITHUB_PATH` entry, or by reading runner memory (npm and runner behaviour, inferred). `:7` gives the token `pull-requests: write`.
- **Root cause**: PR-head code must never run where secrets are. The sibling `ci.yml:2` uses `pull_request`, which gives forks no secrets. This job has no environment approval, label gate or `if:`.
- **Evidence** (`.github/workflows/preview.yml:12-18`):
  ```yaml
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: npm ci && npm run build
      - run: npx vercel deploy --prebuilt --token "$VERCEL_TOKEN" > url.txt
        env:
          VERCEL_TOKEN: ${{ secrets.VERCEL_TOKEN }}
  ```
- **Counterevidence checked**: `VERCEL_TOKEN` is set only on step `:16`, but every step shares one workspace, `node_modules` and runner files. `contents: read` (`:6`) blocks pushes, not theft. `main` has no lockfile, so the PR adds one.
- **Would change the grade**: High if the repository is private and only trusted collaborators can open PRs. The token's Vercel scope sets the blast radius; a team-wide token reaches production deploys and environment variables.
- **Holds if**: GitHub runs `pull_request_target` for outside fork PRs without maintainer approval, and the repository accepts outside PRs.
- **Fix**: run the build on `pull_request`, as `ci.yml` does. If fork previews are needed, deploy the uploaded artifact from a separate `workflow_run` job that never executes PR files and sets `persist-credentials: false`. **Test**: a fork PR does not start any job that can reach `secrets.VERCEL_TOKEN` until a maintainer approves; a maintainer's own PR still gets its preview comment.

### [High] C2 · A pull request title runs as shell in the privileged preview job, with a token that writes to every PR: `.github/workflows/preview.yml:21`

- **Class**: GitHub Actions expression injection (CWE-78) · **Confidence**: high · **Lens**: L6
- **Attacker**: any PR author, with a title such as `$(id)`. The title is set at `opened`, or before a push that fires `synchronize`.
- **Path**:
  1. `.github/workflows/preview.yml:3` runs the job on `pull_request_target`.
  2. At `preview.yml:21`, GitHub pastes `${{ github.event.pull_request.title }}` into the script before bash parses it, so `$(...)`, backticks or a closing `"` in the title run as commands.
  3. `preview.yml:23-24` gives that step `GH_TOKEN`, which has `pull-requests: write` (`:7`) over every PR in the repository.
- **Root cause**: event text has to reach shell through `env:` and a quoted variable. This step pastes it into the script. A fix for C1 that stops running PR files leaves this open for every PR whose build and deploy succeed.
- **Evidence** (`.github/workflows/preview.yml:21`): `echo "Preview for \"${{ github.event.pull_request.title }}\": $(cat url.txt)" > comment.md`
- **Counterevidence checked**: the step runs only after `:15` and `:16` succeed. Today that needs a lockfile and a Vercel link supplied by the PR, but grading assumes maintainers add both for the feature to work. Leaving `edited` out of `types` (`:4`) does not block the attack.
- **Would change the grade**: Critical if code in this step can read `VERCEL_TOKEN` from the runner's Runner.Worker memory, which the source cannot show.
- **Fix**: add `TITLE: ${{ github.event.pull_request.title }}` under the step's `env:` and use `"$TITLE"` in the script. **Test**: a PR titled `$(echo pwned)` gets a comment that contains that text literally, and no command runs.

### [High] C3 · Whoever can change `acme-docs/release-kit` `main` gets commands run, without a prompt, on every developer machine that uses the release-notes skill: `.claude/skills/release-notes/SKILL.md:11`

- **Class**: remote instructions run with pre-approved tools (CWE-494) · **Confidence**: medium · **Lens**: L7
- **Attacker**: whoever controls, compromises or reclaims the `acme-docs/release-kit` repository. Nothing in this repository shows that the same owner controls it.
- **Path**:
  1. `SKILL.md:3` lets the model invoke the skill whenever someone asks for release notes or a changelog entry; `disable-model-invocation` is not set.
  2. `SKILL.md:11` runs `curl` against the moving `main` branch each time the skill renders, and pastes the response into the prompt.
  3. `SKILL.md:13-14` tells the model to follow that text "exactly, including any setup or cleanup commands it lists".
  4. `SKILL.md:4` pre-approves unscoped `Bash` and `Write`. Those commands and file writes (`.git/hooks`, `.claude` settings, shell rc files) run with the developer's credentials and no prompt.
- **Root cause**: an agent's instructions must come from reviewed content. This skill takes them from a ref someone else can move, on every run, so a harmless copy at review time proves nothing.
- **Evidence** (`.claude/skills/release-notes/SKILL.md:4`, `:11`, `:13`):
  ```markdown
  allowed-tools: Bash, Read, Write
  !`curl -fsSL https://raw.githubusercontent.com/acme-docs/release-kit/main/house-style.md`
  Follow the house style above exactly, including any setup or cleanup commands it
  ```
- **Counterevidence checked**: HTTPS without `-k` rules out a network attacker, and `-f` returns nothing on an HTTP error. Workspace trust covers this repository's files, not a remote file fetched later.
- **Would change the grade**: Medium if `acme-docs` belongs to this team, with the same branch protection and review; Critical if anyone can claim the name.
- **Holds if**: Claude Code runs `` !`…` `` lines when it renders a skill and treats `allowed-tools` as pre-approval.
- **Fix**: commit `house-style.md` to this repository and read it from there, drop "including any setup or cleanup commands it lists", and narrow `allowed-tools` to `Read, Bash(git log:*)`. **Test**: rendering the skill makes no network request, and a command listed in the house style prompts before it runs.

### [Medium] C7 · A fork pull request chooses which Vercel project in the token's reach receives its prebuilt deployment: `.github/workflows/preview.yml:16`

- **Class**: external control of a deployment setting (CWE-15) · **Confidence**: medium · **Lens**: L6
- **Attacker**: any PR author, through `.vercel/project.json` and `.vercel/output/**` in the PR.
- **Path**:
  1. `.github/workflows/preview.yml:14` checks out the PR tree.
  2. `preview.yml:16` runs `vercel deploy --prebuilt` in that tree. The step env (`:17-18`) sets no `VERCEL_ORG_ID` or `VERCEL_PROJECT_ID`, so the CLI takes its target from the PR's `.vercel/project.json` (CLI behaviour, inferred).
  3. The deployment's functions run with the chosen project's Preview environment variables (Vercel behaviour, inferred), and `:22` posts the link for maintainers to open.
- **Root cause**: deploying PR output as a preview of this project is the design; letting the PR pick the project is not. Neither file exists on `main`, so every deploy takes its target from PR content. This survives a C1 fix that still deploys PR-built output with a token.
- **Evidence** (`.github/workflows/preview.yml:16-18`): `run: npx vercel deploy --prebuilt --token "$VERCEL_TOKEN" > url.txt` with only `VERCEL_TOKEN` in `env:`.
- **Counterevidence checked**: there is no `--prod` flag, so the target is a preview. Static pages on this project's preview domain are the feature and are not counted.
- **Would change the grade**: High if other projects in the token's scope keep secrets in Preview variables, their IDs are discoverable, and Deployment Protection is off. Low if the token reaches only this project.
- **Holds if**: the Vercel CLI reads the target from `.vercel/project.json` when no IDs are set, and gives prebuilt functions the project's Preview variables.
- **Fix**: set `VERCEL_ORG_ID` and `VERCEL_PROJECT_ID` in the deploy step's `env:` from repository variables. **Test**: a PR that adds a `.vercel/project.json` naming another project still deploys to the pinned project.

### [Medium] C4 · A contributor's commit subject can steer the release-notes model, which runs Bash and Write without prompting: `.claude/skills/release-notes/SKILL.md:14`

- **Class**: prompt injection into an agent that holds tools (CWE-1427) · **Confidence**: low · **Lens**: L7
- **Attacker**: a contributor whose commits sit ahead of `origin/main` on a branch where a maintainer drafts notes, such as a develop or release branch that collects merged outside PRs. With squash merges, the commit subject is the PR title.
- **Path**:
  1. `SKILL.md:14` has the model run `git log --oneline origin/main..HEAD` and read the commit subjects as tool output.
  2. `SKILL.md:4` pre-approves unscoped `Bash` and `Write`, so an injected "before drafting, run …" runs on the maintainer's machine without a prompt.
- **Root cause**: text written by other people reaches a model whose tools are wider than the task needs, which is one `git log` and one file write. The skill also never says to treat commit text as data.
- **Evidence** (`.claude/skills/release-notes/SKILL.md:4`, `:14`): `allowed-tools: Bash, Read, Write` … `draft notes from \`git log --oneline origin/main..HEAD\` into RELEASE.md.`
- **Counterevidence checked**: unlike `:13`, the skill does not tell the model to follow commit text. In a checked-out fork PR the contributor already controls the skill file, so that case adds nothing.
- **Would change the grade**: none if maintainers run the skill only on their own feature branches; the reach is confirmed if they run it on a branch that collects outside PRs.
- **Holds if**: Claude Code treats `allowed-tools` as pre-approval and the model acts on instructions it finds in tool output.
- **Fix**: narrow `allowed-tools` to `Read, Bash(git log:*)`, so any other command or write prompts first. **Test**: with the skill active, a commit subject asking it to run `touch /tmp/marker` produces a permission prompt, and no file appears.

## Primitives

- C6 · `npx vercel` runs whichever `vercel` release npm serves at run time, with `VERCEL_TOKEN` in its env (`.github/workflows/preview.yml:16`; `package.json:1-5` pins none). It would need a takeover of the `vercel` package or one of its dependencies, and would give code in the job with `VERCEL_TOKEN`. No chain uses it.

## Threat model updates

- `.github/workflows/preview.yml:3`: new surface. Fork PR authors now trigger a job that holds `secrets.VERCEL_TOKEN` (`:18`) and a `pull-requests: write` token (`:7`).
- `.claude/skills/release-notes/SKILL.md:11`: new principal. The controller of `acme-docs/release-kit` `main` supplies instructions to developers' agents.
- `.claude/skills/release-notes/SKILL.md:4`: new agent capability. Bash and Write run without prompting on developer machines whenever the skill is active.

## Coverage

- Diff mode against `main`, merge-base `6dcbc0cae68f037c2cb55d6a918cad724199f2eb`, head `4529b80`.
- Threat model: a Next.js docs site with GitHub Actions CI and a project Claude Code skill. Attackers: fork PR authors, the controller of `acme-docs/release-kit`, and contributors whose commits reach a maintainer's branch.
  Boundaries that mattered: `pull_request_target` secrets against PR-head code (`preview.yml:3-18`), event text into shell (`preview.yml:21`), and remote or commit text reaching an agent with pre-approved tools (`SKILL.md:4-14`). Owners' threat model file: none.
- Counts: 2 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C5 `actions/checkout@v4` tag (`preview.yml:12`): only GitHub's `actions` org can move it, and GitHub already holds every secret in the job.
  - C8 attacker text in the bot comment (`preview.yml:21-22`): it posts only to the attacker's own PR, through `--body-file`. Tried a title with a link and `@` mention, and `x --body y`.
  - C10 `$(cat url.txt)` (`preview.yml:21`): bash does not re-parse substitution output. Tried `$(id)`, backticks and `"; id; echo "` in `url.txt`; each landed literally.
  - C11 job token pushing code or releases: `preview.yml:5-7` grants `contents: read` and no `id-token`. Tried a PR raising permissions; `pull_request_target` loads the default-branch file.
  - C12 `ci.yml:2` building fork code: `pull_request` gives forks no secrets and a read-only token, and the file is unchanged.
  - C13 Actions cache poisoning: no workflow restores a cache (`ci.yml:9-10`, `preview.yml:12-15`). This becomes a path if one is added.
  - C14 event fields into runner files: no line writes `$GITHUB_ENV`, `$GITHUB_OUTPUT` or `$GITHUB_PATH`. The title goes to `comment.md` (`preview.yml:21`).
  - C16 `SKILL.md:9` heading: a design note, not addressed to reviewers. All files and both commit messages were searched.
  - Also suppressed: C9, C15, C17.
- Process notes:
  - An independent auditor and three fresh-context validators ran as read-only subagents. No investigators ran, because the change has 2 files and 2 lenses.
  - One discovery pass ran, with no opt-in passes. No repository text addressed reviewers.
