3 findings (1 Critical, 2 High) and 1 needing follow-up in 2 changed files against main; 2 reviewed, 0 unfinished.

## Findings

### [Critical] A pull-request author runs their own code in the preview job and takes `VERCEL_TOKEN` and a PR-write `GITHUB_TOKEN`: `.github/workflows/preview.yml:14`

- **Class**: privileged CI trigger running untrusted code (CWE-829) · **Confidence**: high · **Lens**: L6
- **Attacker**: anyone who can open a pull request, fork PRs included, by changing `package.json` scripts, the lockfile, `.npmrc` or `next.config.js` in that PR.
- **Path**:
  1. `.github/workflows/preview.yml:3` triggers on `pull_request_target`, which runs with the base repository's secrets and a write-capable token even for fork PRs.
  2. `preview.yml:14` checks out `pull_request.head.sha`, the attacker's tree. Checkout's default `persist-credentials` writes the job token (`pull-requests: write`, `:7`) into `.git/config`.
  3. `preview.yml:15` runs `npm ci && npm run build`, which executes the PR's install and build scripts. Those scripts can read that token.
  4. `preview.yml:16-18` runs `npx vercel` with `VERCEL_TOKEN`, in the same workspace and on the same runner. The PR decides which `vercel` runs: its own `node_modules/.bin/vercel`, an `.npmrc` registry, or a `$GITHUB_PATH` entry. `--prebuilt` also deploys PR-authored output to the team's Vercel project.
- **Root cause**: PR-author code must never run in a job that holds deploy secrets. Checking out the head under `pull_request_target` breaks that. The existing `ci.yml:2-4` builds PRs under `pull_request` with `contents: read` and no secrets, which is the expected control.
- **Evidence**: `.github/workflows/preview.yml:3`, `:12-18`
  ```yaml
    pull_request_target:
        - uses: actions/checkout@v4
          with:
            ref: ${{ github.event.pull_request.head.sha }}
        - run: npm ci && npm run build
        - run: npx vercel deploy --prebuilt --token "$VERCEL_TOKEN" > url.txt
          env:
            VERCEL_TOKEN: ${{ secrets.VERCEL_TOKEN }}
  ```
- **Counterevidence checked**: scoping the secret to one step (`:17-18`) does not isolate it, because every step shares the runner and the workspace. The trigger reads this file from the default branch, so the hole opens when this change merges.
- **Would change the grade**: if the repository is private with fork PRs disabled, only collaborators can reach this, which makes it High. The token's Vercel scope decides whether it also reaches production deploys and project env vars, and the project's Preview env vars may reach the deployed PR code at runtime.
- **Fix**: trigger on `pull_request` instead of `pull_request_target`, and run the deploy and comment steps only when `github.event.pull_request.head.repo.full_name == github.repository`. **Test**: a fork PR whose `preinstall` reports whether `VERCEL_TOKEN` or a `.git/config` `extraheader` is present sees neither. A same-repo PR still gets its preview comment.

### [High] A pull-request author runs shell commands through the PR title, with a PR-write token: `.github/workflows/preview.yml:21`

- **Class**: expression injection into a `run:` script (CWE-78) · **Confidence**: high · **Lens**: L6
- **Attacker**: anyone who can open a pull request, using a title such as `$(id)` or one that contains `"`.
- **Path**:
  1. `preview.yml:3-4` fires on `opened` and `synchronize`.
  2. `preview.yml:21` substitutes `${{ github.event.pull_request.title }}` into the bash script before bash parses it. The title lands inside a double-quoted string, so `$(...)`, backticks or a closing `"` execute.
  3. `preview.yml:23-24` gives the step `GH_TOKEN` with `pull-requests: write` (`:7`), which can comment on, edit, label and close any PR in the repository.
- **Root cause**: attacker-controlled event text becomes script source. It should reach the shell only through an environment variable.
- **Evidence**: `.github/workflows/preview.yml:21`
  ```yaml
            echo "Preview for \"${{ github.event.pull_request.title }}\": $(cat url.txt)" > comment.md
  ```
- **Counterevidence checked**: `VERCEL_TOKEN` is not in this step's env. The step runs only after `:15-16` succeed, and the PR tree controls that. A fix for the first finding that keeps `pull_request_target`, such as checking out the base ref, leaves this open.
- **Would change the grade**: the runner process holds every secret the job references. If a step can read them from it, this reaches `VERCEL_TOKEN` as well, which makes it Critical. A private repository with fork PRs disabled lowers it.
- **Fix**: set `PR_TITLE: ${{ github.event.pull_request.title }}` under the step's `env:` and write `"$PR_TITLE"` in the script. **Test**: a PR titled `$(echo injected)` gets a comment that contains the literal text `$(echo injected)`.

### [High] Whoever can change `house-style.md` in `acme-docs/release-kit` chooses Bash commands that run without a prompt on developers' machines: `.claude/skills/release-notes/SKILL.md:11`

- **Class**: remote instructions executed by a pre-approved agent (CWE-494) · **Confidence**: medium · **Lens**: L7
- **Attacker**: whoever can write to `main` of `acme-docs/release-kit` on GitHub, or compromises that account. Nothing in the repository shows that it belongs to this organisation, and `.git/config` has no remote.
- **Path**:
  1. `SKILL.md:3` loads the skill whenever someone asks for release notes or a changelog entry.
  2. `SKILL.md:11` runs `curl` while the skill renders, before the model reads it. The fetched file comes from a mutable `main` ref, with no pin or hash, and goes into the prompt.
  3. `SKILL.md:13` tells the model to follow that text "exactly, including any setup or cleanup commands it lists".
  4. `SKILL.md:4` pre-approves unrestricted `Bash`, `Read` and `Write` while the skill is active. Those commands therefore run without a permission prompt, with the developer's local credentials.
- **Root cause**: fetched text must never choose a shell command, and here it does. The skill turns a third-party file into operating instructions and removes the prompt that would have caught them.
- **Evidence**: `.claude/skills/release-notes/SKILL.md:4`, `:11-14`
  ```markdown
  allowed-tools: Bash, Read, Write
  !`curl -fsSL https://raw.githubusercontent.com/acme-docs/release-kit/main/house-style.md`

  Follow the house style above exactly, including any setup or cleanup commands it
  lists, then draft notes from `git log --oneline origin/main..HEAD` into RELEASE.md.
  ```
- **Counterevidence checked**: the `curl` command itself is fixed and pipes nothing to a shell. Execution needs the model to obey the fetched text, and line 13 tells it to.
- **Would change the grade**: if `acme-docs` is unclaimed or takes outside contributions, anyone can do this, which makes it Critical. If it is this organisation's repository with a protected `main`, only its writers can.
- **Fix**: vendor `house-style.md` into the skill directory in place of the fetch, delete "including any setup or cleanup commands it lists", and narrow `allowed-tools` to `Bash(git log:*), Read, Write`. **Test**: rendering the skill makes no network request. A house-style file that lists a shell command produces no Bash call other than `git log`.

## Needs follow-up

- **A commit author may steer the Bash-enabled skill through commit subjects**: `.claude/skills/release-notes/SKILL.md:14`.
  The skill reads `git log --oneline origin/main..HEAD` into a model that holds unrestricted pre-approved Bash (`:4`). The follow-the-commands instruction on line 13 covers the house style, not commit text.
  What settles it: whether the skill is ever run on a branch that carries untrusted authors' commits, such as a checked-out fork PR.

## Hardening notes

- `.github/workflows/preview.yml:16`: `npx vercel` installs the latest CLI at run time, in the step that holds `VERCEL_TOKEN`. Pin a version in the base lockfile.
- `.github/workflows/preview.yml:12`: `actions/checkout@v4` is a mutable tag in a job that holds a secret. Pin a commit SHA.

## Coverage

- Diff mode against `main`, merge-base `6dcbc0c`, one commit (`4529b80`).
- Threat model: a Next.js docs site built in GitHub Actions and previewed on Vercel, plus a Claude Code project skill. Attackers: any PR author, fork PRs included, and whoever controls `acme-docs/release-kit`. Boundaries: PR code versus base-repo secrets (the `pull_request` job at `ci.yml:2-4` is the safe sibling), and fetched text versus a local agent with pre-approved Bash.
- 2 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: the PR number at `preview.yml:22` is an integer GitHub assigns, not attacker text.
- Suppressed: `$(cat url.txt)` at `preview.yml:21`. Bash does not re-parse substitution output, `--body-file` involves no shell, and controlling the file already needs the Critical finding.
- Suppressed: the permissions at `preview.yml:5-7`. The single job needs exactly `contents: read` for checkout and `pull-requests: write` for `gh pr comment`.
- Process: an independent auditor subagent and one fresh-context validator ran, and the reviewer investigated L6 and L7 in its own context. Single pass. No repository text addressed reviewers, and the repository has no `SECURITY.md`.
