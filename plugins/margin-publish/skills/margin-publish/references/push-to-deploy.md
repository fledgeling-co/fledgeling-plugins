# Publish on push: a site repo on Egress

A push to the site repo's `main` on Egress runs a two-job workflow: `build` assembles the site from git with no
secrets, and `publish` receives only that bundle, runs the pinned publisher and holds the deploy key through
the Egress environment `margin`. The job VM reaches Margin over public HTTPS. Nothing in the tailnet is exposed,
and Margin never reaches into it. The design and its review are on the decision page
`docs/decisions/2026-12-17-margin-egress-deploy.html` in the Margin repo.

Work through these in order. Steps 1 to 3 run once per repo; step 6 is every later deploy.

## 1. The repo's origin is Egress

```bash
git -C <repo> remote -v                      # origin should be http://127.0.0.1:9879/<name> (egress.local:<name>)
git -C <repo> remote rename origin github    # only if origin is still GitHub
git -C <repo> remote add origin egress.local:<name>
git -C <repo> push -u origin main            # pushing a new name creates the repository on Egress
```

Keep the `github` remote read-only for 30 days, then archive the GitHub repo and disconnect any Vercel git
integration. Archiving is outward-facing: confirm it with the person first. A site that lives in a folder of a
larger repo moves to its own repo first (`git subtree split`), the new repo becomes the source of truth, and
the old folder keeps only a README pointing at it.

## 2. Files in the repo

- `margin.json`: `{ "project": "<site project id>", "dir": "out" }`
- `margin.assets.json`: files that live only in Margin (see SKILL.md, path A). Generate it with
  `margin-publish assets export`, then keep only the paths that are not in git.
- `.marginignore`: one path per line, relative to the repo root, removed from the bundle before publishing:
  build sources, `README.md`, `STATUS.html`, `package*.json`, `vercel.json`, the three margin files and
  `.github`.
- `.github/workflows/margin.yml`: copy [../assets/margin.yml](../assets/margin.yml), then fill in the site's
  project id, the repo name and the publisher's current SHA-256
  (`curl -fsSL https://margin.fledgeling.app/cli/margin-publish.mjs.sha256`). The project id is written into
  the workflow rather than read from the repo's files, so a pushed change cannot point the key at another
  site. If the site has a build step, add it to the `build` job before the bundle is assembled.

Check the bundle matches what is live before the first push:

```bash
mkdir -p /tmp/b/site && git -C <repo> archive HEAD | tar -x -C /tmp/b/site
# remove the .marginignore paths, copy margin.assets.json to /tmp/b, then:
(cd /tmp/b && MARGIN_DEPLOY_KEY=… node /tmp/margin-publish.mjs publish --project <id> --dir site --dry-run)
```

A first run that reports `0 to upload` publishes exactly the live site.

## 3. The deploy environment on the worker

The worker that runs the repo's jobs keeps the key, and a push is claimed only by a worker that has the job's
environment bound. On this Mac that worker is `egress-lukes-macbook-pro` and the CLI is
`/Applications/Egress.app/Contents/MacOS/egress`. Egress 1.0.92 or later ships its own `age` and finds the
running installation's secrets folder itself, so none of this needs sudo, `--dir` or environment variables.
Find the repo id with the Egress MCP `repositories` tool, and record it in the clone once with
`git -C <repo> config egress.repoId <repo-id>` so the clone-based Egress commands work.

```bash
EG=/Applications/Egress.app/Contents/MacOS/egress
$EG repo secret set <repo-id> margin < <0600 key file>          # MARGIN_DEPLOY_KEY=… on stdin
$EG repo env set --scope margin --ref main --workflow margin.yml --job publish \
  --pin "$(shasum -a 256 <repo>/.github/workflows/margin.yml | cut -d' ' -f1)" <repo-id> margin
$EG repo env list <repo-id>
```

The pin releases the key only to those exact workflow bytes, so any edit to `margin.yml` needs `repo env set`
again with the new hash.

**Who can deploy without a countersignature.** The key is released on a push of `main`, of the pinned
workflow and job, at a commit an approver pushed. Egress's git port has no authentication yet, so any process
on the Mac can push as you. For intranet sites, make the pushing node an approver and every push deploys:

```bash
$EG repo allow <repo-id> egress-lukes-macbook-pro --reader --writer --runner --approver
```

For client-facing sites (guardian, asx-demo, investorlink), leave the pushing node off the approvers so each
deploy waits for `egress repo approve` from an approver node.

A worker's first secret needs its store set up: `identity.txt` (this worker's age identity, from the app's
`Contents/Helpers/age-keygen`) and `recipients.txt` (that identity's recipient and an offline recovery
recipient) in the secrets folder `repo secret set` names when it refuses. On this Mac both exist; the recovery
key's private half is the Vault item `Egress secrets recovery key - Lukes MacBook Pro`.

## 4. Push and watch

```bash
git -C <repo> push origin main
```

Follow it with the Egress MCP `workflow_runs` and `attempt_log` tools, or `egress repo attempts <repo-id>`
and `egress repo log <attempt>`. The publish step ends with `live: version <id>`.

## 5. When a deploy does not happen

| Symptom | Cause | Fix |
|---|---|---|
| No run starts | No worker has the `margin` environment bound in the folder its daemon reads, `margin.yml` is not on `main`, or the workflow allow-list excludes it | `egress repo env list <repo-id>`; `egress repo workflows <repo-id>` |
| Publish waits for approval | The commit was not pushed by an approver, or `margin.yml` changed since the pin | Approve, or re-run `repo env set` with the new hash |
| `holds no margin scope` | The key was never stored on this worker | Step 3, `repo secret set` |
| The publisher's checksum fails | Margin shipped a new publisher | Update the SHA-256 in `margin.yml`, then re-pin |
| Deploys stop after one was killed | An unverified end holds the environment | `egress repo env clear <repo-id> margin` |
| `409` stale | An older commit's run finished after a newer one | Nothing; the newer version is live |

## 6. Rotating the key

Mint a second key (two may be live), replace it in Vault and with `repo secret set`, push once to prove it,
then revoke the old one with `site-deploy-key.ts revoke`.
