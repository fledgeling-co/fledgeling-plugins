# What a deploy key can do

A deploy key is a 256-bit random string with the prefix `mgn_dk_`, stored in Margin only as its SHA-256 hash
and re-read on every call. It is bound to one site project, expires within 365 days, and a site may hold two
live keys at once so one can be rotated without a failed deploy in between.

It can:

- ask which files the site is missing, get upload tokens for content-addressed paths under its own site, and
  record and activate a version (`/api/projects/<id>/versions/missing`, `/upload`, `/versions`);
- read the site's live version and its file list (`/versions/current?files=1`);
- re-activate one of the site's earlier versions (rollback).

It cannot:

- change the site's access, password, domains, rules, redirects or name, or create a site;
- touch any other site: a key naming another site gets `404`, the same answer as no site;
- manage keys: the deploy-key routes need an admin session;
- fall back to a cookie: a present but bad `Authorization` header is `401`;
- publish to a forward site or an archived one.

The checks behind those lines:

- Uploads are immutable. A token never overwrites an existing blob and lasts ten minutes. Blob's completion
  callback re-hashes each upload and deletes it when the bytes do not match the hash in its name.
- A version goes live only if every file it lists exists at its stated size and has been verified, or was
  already served by an earlier version of the same site. Up to 256 MB of unchecked uploads are re-hashed when
  the version is recorded; above that the publish answers `409` until the callbacks land.
- Credential-looking files are refused by Margin itself, not only by the publisher.
- Publishing the same commit with the same files again returns the existing version, and a commit older than
  the live version's is refused (`409`), so a slow run cannot roll a site back.

What it does not establish: Egress issues no OIDC token, so Margin cannot prove a call came from an Egress
job. The repo, commit and run shown on a version are recorded as the key holder asserted them. A leaked key can
replace one site's content until it is revoked, and revocation takes effect on the next call.

CI never holds `MONGODB_URI` or `SITES_READ_WRITE_TOKEN`. With them a job could rewrite any site, its access and
every stored file, and MongoDB's port is not reachable from the job VM anyway (it allows outbound HTTPS only).
