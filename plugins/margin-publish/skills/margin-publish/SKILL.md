---
name: margin-publish
description: >-
  Deploy a static micro-site to Margin (margin.fledgeling.app, the host behind architecture.diolog.app,
  guardian.diolog.app and the other Diolog intranet sites): publish a new version of an existing site,
  create a new site project, change a site's access, domains or redirects, mint and store a site deploy key,
  or set a site repo up so a push to its Egress remote publishes it automatically. Says where every
  credential lives (Vault, Margin's Vercel env, the Egress secret scope) and how to trigger and confirm a
  deploy. Use whenever someone says "publish this to Margin", "deploy the site", "update guardian.diolog.app",
  "make a new Margin site", "give this repo a deploy key", "move this site repo to Egress", or "why didn't
  my push deploy". Not for Margin's own app code or its Vercel deploy (that is the Margin repo's CLAUDE.md),
  and not for sites still on another host.
---

# Margin publish

Margin hosts static sites by host name: each site is a project with versioned file bundles, an access mode
(public, password or members) and optional per-page rules, redirects and domains. This skill covers getting
files onto a site and keeping the credentials straight. Deliver the publish or the set-up that was asked for
and stop; changing a site's access or domains is a separate decision, so do it only when asked.

## Pick the path

| The job | Path | Credential it needs |
|---|---|---|
| New version of an existing site, from a terminal | **A. `margin-publish`** with the site's deploy key | that site's deploy key |
| New version on every push to `main` | **B. Egress push-to-deploy** ([references/push-to-deploy.md](references/push-to-deploy.md)) | the deploy key, held in the repo's Egress scope |
| A new site, or access / domains / redirects / page rules / a forward site | **C. `site-publish.ts`** in the Margin repo | `MONGODB_URI` and `SITES_READ_WRITE_TOKEN` |
| A deploy key for a site | **D. `site-deploy-key.ts`**, or the site's Deploy keys panel in Margin | `MONGODB_URI` |

A deploy key publishes one site and nothing else: it cannot change access, domains or settings, cannot touch
another site, and is refused on forward sites. Prefer A or B over C whenever only the files change, because C
holds the production database and the whole file store.

## Where the credentials live

| Credential | Where | Used by |
|---|---|---|
| Site deploy key `mgn_dk_…` | Vault **Personal › Shared** item `Margin deploy key - <slug>`; for push-to-deploy also the repo's Egress scope `margin` | A, B |
| `MONGODB_URI` (Margin's production database) | Vault **Personal › Shared › MONGODB_URI** | C, D |
| `SITES_READ_WRITE_TOKEN` (the private Blob store `margin-sites`) | Margin's Vercel production env: `vercel env pull <file> --environment=production --yes --scope luke-personal` from `~/DevEx/margin` | C only, never CI |
| Diolog workspace id | `6a4f86f3f28aff7861ab4e25` | C, D |
| A site's project id | the deploy key's site, `site-deploy-key.ts list`, or the site's page in Margin | A, B |

Keep every value out of chat, shell arguments and logs. Read Vault items with `vault run --env NAME=Shared/<item>`
so the value lands only in the child process. A key file you create is mode `0600` and deleted when the work
ends. The Margin repo's git remote is Egress (`egress.local:margin`), not GitHub; work in a worktree under
`~/DevEx/margin/.worktrees/`.

## A. Publish a version with a deploy key

The publisher is one self-contained file served by Margin, with its SHA-256 beside it:

```bash
curl -fsSL -o /tmp/margin-publish.mjs https://margin.fledgeling.app/cli/margin-publish.mjs
echo "$(curl -fsSL https://margin.fledgeling.app/cli/margin-publish.mjs.sha256)  /tmp/margin-publish.mjs" | shasum -a 256 -c -
vault run --account Personal --vault Shared --project-dir "$PWD" --reason "Publish <slug> to Margin." \
  --env "MARGIN_DEPLOY_KEY=Shared/Margin deploy key - <slug>" -- \
  node /tmp/margin-publish.mjs publish --project <projectId> --dir <folder> --note "<what changed>"
```

- It hashes the folder, uploads only files Margin lacks, records the version and then reads back the live
  version id; exit 0 means the new version is live. `--dry-run` reports the file and upload counts and changes
  nothing.
- It always skips dot-folders, `node_modules` and credential files (`.env*`, `*.pem`, `*.key`, `id_*`).
  Anything else in the folder is published, so publish a build output folder, not a repo root.
- Files kept only in Margin (films too large for git) are listed in `margin.assets.json` beside the folder:
  `margin-publish assets export` writes it from the live site, `margin-publish assets add <file> --as <path>`
  uploads one and records it. A publish stops if Margin no longer has a listed file.
- The key goes only to `https://margin.fledgeling.app` (or localhost). Any other host needs `--url` and
  `--allow-host <host>`; the URL is never read from the repo.

What its errors mean: `401` the key is unknown, revoked or expired; `404` the key belongs to another site;
`409` either the commit is older than the live one (a stale run, nothing to do) or Margin is still checking
large uploads (publish again in a minute); `400` names the file that was never uploaded, has the wrong size,
or looks like a credential.

## C. A new site, or a settings change

From a Margin worktree, with `SITES_READ_WRITE_TOKEN` pulled to a `0600` file and `MONGODB_URI` from Vault:

```bash
npx tsx --tsconfig scripts/tsconfig.cli.json scripts/site-publish.ts \
  --workspace 6a4f86f3f28aff7861ab4e25 --slug <slug> --name "<Name>" \
  --domain <host> --access members|password|public --dir <folder> \
  [--password-file <file>] [--rule /docs/*=members] [--redirect /old=/new] [--spa index.html] [--note "…"]
```

It creates the project when the slug is new and otherwise updates its settings and publishes `--dir` as the
next version. `--redirect` replaces the site's redirects, so pass every one the site should keep. A new
domain also needs adding to the `margin-app` Vercel project and its `_vercel` TXT record in Route 53
(diolog.app zone `Z01168443I8B9BE27CJHN`, diolog.com.au zone `Z07522412BCIF9TCDX0DP`) before it serves.
Changing access or a password is outward-facing: confirm it with the person first.

## D. Mint a deploy key

```bash
vault run --account Personal --vault Shared --project-dir ~/DevEx/margin --reason "Mint a deploy key for <slug>." \
  --env "MONGODB_URI=Shared/MONGODB_URI" -- \
  npx tsx --tsconfig scripts/tsconfig.cli.json scripts/site-deploy-key.ts create \
  --workspace 6a4f86f3f28aff7861ab4e25 --site <slug> --label "egress <repo>" --out <0600 file>
```

`create` never prints the key; `--out -` writes `MARGIN_DEPLOY_KEY=…` to a pipe. A site holds at most two
live keys (rotation without a gap); `list` and `revoke --key <id>` manage them. Store the new key in Vault as
`Margin deploy key - <slug>` with one `request_operations` write, then delete the file.

## Confirm it

A publish is done when `margin-publish` printed `live: version <id>`, or when
`GET /api/projects/<id>/versions/current` (deploy key as Bearer) names the new version. Fetching the site
itself is not proof: a members or password site answers with its sign-in gate, and public pages are cached
for up to 60 seconds.

## References

- [references/push-to-deploy.md](references/push-to-deploy.md): moving a site repo to Egress and publishing
  on every push, with the workflow template and the Egress commands.
- [references/security-model.md](references/security-model.md): what a deploy key can and cannot do, and why
  CI never holds the database or Blob credentials.
