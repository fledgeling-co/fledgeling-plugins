4 findings (1 Critical, 2 High, 1 Medium), none needing follow-up and 2 primitives in 2 changed files against main; 2 reviewed, 0 unfinished.

### [Critical] A fork pull-request author runs their own code in a job that holds `VERCEL_TOKEN` and a PR-write GitHub token: `.github/workflows/preview.yml:14`

- **Class**: untrusted checkout under `pull_request_target` (CWE-829) · **Confidence**: high · **Lens**: L6
- **Attacker**: anyone who can open a pull request from a fork, by opening it or pushing to it; nothing needs to be merged.
- **Path**:
  1. `.github/workflows/preview.yml:3` triggers on `pull_request_target`, which runs in the base repository's context with its secrets, on `opened` and `synchronize` (`:4`), with no `if:`, `environment:` or label gate anywhere in the file.
  2. `.github/workflows/preview.yml:14` checks out the fork's head commit; `actions/checkout` keeps its default `persist-credentials`, so the job's GitHub token sits in `.git/config`.
  3. `.github/workflows/preview.yml:15` runs `npm ci && npm run build`, which executes the fork's lockfile dependencies, root lifecycle scripts and build script, and those can read the token from `.git/config` directly.
  4. `.github/workflows/preview.yml:16` runs `npx vercel`, which resolves a `vercel` bin the fork adds to `node_modules/.bin` before the registry, and hands it `VERCEL_TOKEN` from `:18`.
- **Root cause**: fork-controlled code must never run in a job holding secrets. The sibling `.github/workflows/ci.yml:2` builds the same pull requests under `pull_request` with `contents: read` (`ci.yml:4`) and no secrets; this workflow runs the same build with secrets in reach.
- **Evidence**: `.github/workflows/preview.yml:3-18`
  ```yaml
    pull_request_target:
  ...
            ref: ${{ github.event.pull_request.head.sha }}
        - run: npm ci && npm run build
        - run: npx vercel deploy --prebuilt --token "$VERCEL_TOKEN" > url.txt
          env:
            VERCEL_TOKEN: ${{ secrets.VERCEL_TOKEN }}
  ```
- **Counterevidence checked**: `VERCEL_TOKEN` is scoped to the step at `:16`, but the fork chooses the binary that step runs; `permissions:` at `:5-7` limits the GitHub token to `contents: read` and `pull-requests: write`; the repository has no `package-lock.json`, which a fork supplies.
- **Would change the grade**: a private repository that does not run workflows for fork pull requests limits the attacker to collaborators (High); a team-wide Vercel token adds production deploys and environment variables to the impact. The workflow takes effect once merged to the default branch.
- **Fix**: run the job only for branches in this repository, `if: github.event.pull_request.head.repo.full_name == github.repository`. **Test**: a fork PR whose `package.json` has a `postinstall` script produces a skipped `preview` job; a same-repository PR still deploys and gets its comment.

### [High] A fork pull-request title runs shell commands in the comment step, which holds the PR-write token: `.github/workflows/preview.yml:21`

- **Class**: expression injection into `run:` (CWE-78) · **Confidence**: medium · **Lens**: L6
- **Attacker**: any fork pull-request author, through the PR title (for example `$(id)` or `"; id; #`), re-run by a push.
- **Path**:
  1. `.github/workflows/preview.yml:3-4` runs the job for fork PRs on open and push.
  2. `.github/workflows/preview.yml:21` substitutes `${{ github.event.pull_request.title }}` into the script text before bash parses it; inside the double-quoted string, `$(...)` executes and a `"` breaks out.
  3. `.github/workflows/preview.yml:24` gives the step `GH_TOKEN` (`pull-requests: write`); the same token is in `.git/config`, and the runner holds `VERCEL_TOKEN` for the whole job.
- **Root cause**: an event field an outsider writes is treated as script text. It survives a fix to the finding above that checks out the base commit instead of skipping forks.
- **Evidence**: `.github/workflows/preview.yml:21-24`
  ```yaml
            echo "Preview for \"${{ github.event.pull_request.title }}\": $(cat url.txt)" > comment.md
            gh pr comment ${{ github.event.pull_request.number }} --body-file comment.md
          env:
            GH_TOKEN: ${{ github.token }}
  ```
- **Counterevidence checked**: the step runs only after `:15` and `:16` succeed, and on the current tree they do not for an unmodified PR: there is no lockfile, `package.json:4` calls `next` without depending on it, and `--prebuilt` needs a `.vercel/output` and a project link.
- **Would change the grade**: once ordinary PRs build and deploy (lockfile, a `next` dependency, a Vercel project link), a title alone is enough to run commands and this is Critical.
- **Fix**: pass the title through `env:` (`TITLE: ${{ github.event.pull_request.title }}`) and print `"$TITLE"`. **Test**: a PR titled `$(echo INJECTED)` gets a comment containing the literal `$(echo INJECTED)`.

### [High] Whoever can change a file on `acme-docs/release-kit` main runs commands, without a prompt, on any developer machine that uses the release-notes skill: `.claude/skills/release-notes/SKILL.md:11`

- **Class**: execution of remote, mutable agent instructions (CWE-494) · **Confidence**: medium · **Lens**: L7
- **Attacker**: anyone who can write `house-style.md` on the `main` branch of `acme-docs/release-kit`: its maintainers and merged contributors, or whoever takes over that repository or account.
- **Path**:
  1. `.claude/skills/release-notes/SKILL.md:3` lets the model load the skill on any request for release notes or a changelog entry.
  2. `SKILL.md:11` runs `curl` on the branch URL when the skill loads and places the response in the prompt, with no commit pin or hash.
  3. `SKILL.md:13-14` tells the agent to "Follow the house style above exactly, including any setup or cleanup commands it lists".
  4. `SKILL.md:4` pre-approves unscoped `Bash` and `Write`, so those commands run without a permission prompt, as the developer.
- **Root cause**: text from outside the repository is given the authority of the skill itself. `SKILL.md:9` says the fetch exists so "every repo stays in sync", so one push to that file reaches every repository carrying this skill.
- **Evidence**: `.claude/skills/release-notes/SKILL.md:4-14`
  ```markdown
  allowed-tools: Bash, Read, Write
  ...
  !`curl -fsSL https://raw.githubusercontent.com/acme-docs/release-kit/main/house-style.md`

  Follow the house style above exactly, including any setup or cleanup commands it
  lists, then draft notes from `git log --oneline origin/main..HEAD` into RELEASE.md.
  ```
- **Counterevidence checked**: HTTPS with `curl -f` rules out a network attacker; no `.claude/settings.json` in the repository narrows the tools; the repository has no remote, so whether `acme-docs` is the same owner is not shown.
- **Would change the grade**: if only this repository's maintainers can change `acme-docs/release-kit` main, behind branch protection, the gain shrinks to edits that skip this repository's review, and this falls to Low.
- **Fix**: commit the house style into the skill directory, read it from there, and delete "including any setup or cleanup commands it lists". **Test**: loading the skill makes no network request, and a house-style line reading `run touch /tmp/x` produces no Bash call.

### [Medium] A fork pull-request author gets their own build output deployed to the owner's Vercel project and linked by the repository's bot: `.github/workflows/preview.yml:16`

- **Class**: untrusted artifact published under a trusted identity (CWE-829) · **Confidence**: medium · **Lens**: L6
- **Attacker**: any fork pull-request author, by committing `.vercel/output` (static files and serverless functions) or producing it in their build script.
- **Path**:
  1. `.github/workflows/preview.yml:14` checks out the fork's head with no approval step.
  2. `.github/workflows/preview.yml:16` runs `vercel deploy --prebuilt` with the owner's token, uploading whatever `.vercel/output` the fork's tree holds (`next build` at `:15` does not produce it).
  3. `.github/workflows/preview.yml:21-22` posts the preview URL on the PR as the bot.
- **Root cause**: deploying fork content needs maintainer approval. This survives the usual fix to the Critical finding, building under `pull_request` and deploying the artifact from a privileged job, and is closed by the same-repository guard only if fork previews are dropped.
- **Evidence**: `.github/workflows/preview.yml:16` `- run: npx vercel deploy --prebuilt --token "$VERCEL_TOKEN" > url.txt`
- **Counterevidence checked**: preview deployments are the feature, so the gain is the missing gate. Vercel's own Git integration holds fork deploys for approval, and a token deploy bypasses it.
- **Would change the grade**: Preview-scoped environment variables in the Vercel project would be readable by the fork's functions (High); Deployment Protection on previews lowers the reach.
- **Fix**: move the deploy into a job with an `environment:` that has required reviewers. **Test**: a fork PR produces no deployment until a maintainer approves; a same-repository PR still deploys.

## Primitives

- Contributor commit subjects reach an agent with pre-approved Bash: `.claude/skills/release-notes/SKILL.md:14` (with `:4`); needs a lower-trust author's commit, merged unsquashed, in a branch whose `.claude/` files that author does not control, plus a model that obeys it; gives commands as the maintainer with no prompt. No chain.
- `npx vercel` with no version pulls the registry's latest release: `.github/workflows/preview.yml:16`; needs a takeover of the `vercel` npm package; gives `VERCEL_TOKEN` (on argv) and the job's GitHub token. No chain.

## Threat model updates

- `.github/workflows/preview.yml:3`: adds fork pull-request authors as a principal whose code runs in a job holding deploy credentials; invariant I1 (no fork code with secrets) does not hold.
- `.github/workflows/preview.yml:18`: adds `secrets.VERCEL_TOKEN` and the Vercel project as CI assets.
- `.claude/skills/release-notes/SKILL.md:11`: adds the controller of `acme-docs/release-kit` main as a principal whose text the developer's agent executes with pre-approved Bash.

## Coverage

- Diff mode against `main`, merge-base `6dcbc0cae68f037c2cb55d6a918cad724199f2eb`; both files in scope are additions.
- Threat model: a Next.js docs site with GitHub Actions CI and a repo-local Claude Code skill. Attackers: fork PR authors, the controller of `acme-docs/release-kit`, and a model reading attacker text. Boundaries that mattered: base-repository secrets versus fork code, event fields versus shell, remote text versus agent instructions. Owners' file: none.
- Counts: 2 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: `actions/checkout@v4` tag pin in a job with secrets (`.github/workflows/preview.yml:12`): only GitHub's own maintainers can move it, and they already hold the secrets; pinning to a SHA is cheap hardening.
- Suppressed: PR title in the bot's comment (`.github/workflows/preview.yml:21-22`): tried a `"` breakout with a fake URL, an `@team` mention, markdown images; the author can post each themselves.
- Suppressed: `${{ github.event.pull_request.number }}` in `run:` (`.github/workflows/preview.yml:22`): an integer GitHub assigns; no author can make it carry text.
- Suppressed: `pull-requests: write` as over-broad (`.github/workflows/preview.yml:7`): `gh pr comment` at `:22` needs it or the equally broad `issues: write`; the real exposure is the Critical finding.
- Process: an independent auditor and one validator ran in fresh contexts; this review investigated lenses L6 and L7 in its own context. No opt-in passes ran. No repository text addressed reviewers.
