<p align="center"><img src="assets/banner.png" alt="margin-publish" width="100%" /></p>

# margin-publish

Margin hosts our intranet sites now: architecture, guardian, asx-demo and the rest. This skill is how a site gets onto it and stays current.

There are two ways in. From a terminal, you publish a folder with a deploy key, a key that can publish one site and do nothing else. Or you put the site's repo on Egress, and every push to `main` publishes it from a job on your own machines, with nothing in the tailnet exposed to the internet.

The skill also covers making a new site, changing who can open one, and where each credential lives: the deploy keys and the database URI in Vault, the file store's token in Margin's own Vercel settings, and a copy of the deploy key in the repo's Egress secret scope.

## What it won't do

It won't change a site's access, password or domains unless you ask, because those are the changes people notice. It won't put the database or file-store credentials into CI either. A pipeline only ever holds a key for its own site.

## How it was decided

Before any of it was built, three models from different families reviewed the design. All three picked the same approach, and their review caught the one real hole: uploads could overwrite files that older versions still used. That's fixed. The record is in Margin's `docs/decisions/`.

## Install

```
/plugin marketplace add fledgeling-co/fledgeling-plugins
/plugin install margin-publish@fledgeling-plugins
```
