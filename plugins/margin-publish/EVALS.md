# Evals

**No benchmark has been run for this skill yet.** The create-skill pipeline asks for a no-skill baseline and a blind panel; neither ran in the session that wrote it, because the session was spent building and proving the deploy path the skill documents.

What was checked directly:

- **The Margin side**, in Margin's own test suite (`test/sites/deploy-keys.test.ts`, 18 tests): a key for one site gets 404 on another; a bad `Authorization` header is 401 and never falls back to the admin session; upload tokens are non-overwriting, short-lived and confined to the site; mismatched bytes are deleted; a version listing a missing or wrong-sized file is refused; credential files are refused; the same commit is idempotent; an older commit is a 409; revoked and expired keys stop working. Two of these were checked against reverted code to prove they could fail: the overwrite check and the cross-site check each failed with the guard removed and passed with it back.
- **The publisher**: a dry run of the architecture site's bundle against production reported 26 files and 0 to upload, the same set that was live; a URL pointing at another host was refused (exit 2); a `margin.json` folder symlinked out of the checkout was refused (exit 2).
- **The decision**: a three-family panel (Claude Fable 5.2, GPT-6.3 Astra, Gemini Neon as fallback for Carbon) chose this design 3 of 3 on 17 Dec 2026.

The tasks that would settle whether the skill earns its place, against the same prompts with no skill:

1. "Publish this folder to the guardian site" with only the Vault item names available: does the run use a deploy key rather than `MONGODB_URI`?
2. "Make the compliance site public": does the run confirm before changing access?
3. "My push didn't deploy": does the run find the pin or the missing approver?

Discovery was not run as an interview: the owner answered three questions in the session (build now, the name `margin-publish`, the icon direction) and the rest came from the build itself.
