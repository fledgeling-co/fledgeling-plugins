2 findings (1 High, 1 Low) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] A history author can make `dulwich filter-branch --tree-filter` write attacker-chosen bytes to any path the user can write: `dulwich/filter_branch.py:183`

- **Class**: path traversal / arbitrary file write (CWE-22), exposed by this change · **Confidence**: high · **Lens**: L3
- **Attacker**: whoever authored history the user later rewrites (a repository they serve for clone or fetch). They plant a blob whose top-level tree entry is named, for example, `/proc/self/cwd/.git/config` or `../../../home/<user>/.bashrc`, in any commit on the branch being rewritten.
- **Path**:
  1. Fetched trees keep unvalidated names. `dulwich/object_store.py:2863` checks only the pack checksum, and `dulwich/objects.py:1583-1594` stores names without applying the `Tree.check` rules at `dulwich/objects.py:1621`.
  2. `dulwich/filter_branch.py:439` starts `process_commit`, which walks every ancestor (`:263-264`) and calls `_apply_tree_filter` for each commit (`:284-285`).
  3. `dulwich/filter_branch.py:183` hands the tree and an empty temp dir to the caller's callback and leaves checkout to it (`:180-182`).
  4. `dulwich/cli.py:6361` builds `Path(tmpdir) / entry.path.decode()`. An absolute name discards `tmpdir` and `..` climbs out of it. `dulwich/cli.py:6367` then writes the attacker's blob there.
- **Root cause**: on `main`, the import at `dulwich/porcelain/__init__.py:8183` failed, so the CLI tree-filter path could not run. This module makes it live, and it leaves materialising untrusted trees to callers with no validated checkout. Dulwich's own checkout enforces `validate_path` (`dulwich/index.py:2227-2228`), but this export skips it.
- **Evidence**: `dulwich/filter_branch.py:183`, then `dulwich/cli.py:6358-6367`:
  ```python
  new_tree_sha = self.tree_filter(tree_sha, tmpdir)
  # cli.py
  for entry in tree.iteritems():
      path = Path(tmpdir) / entry.path.decode()
      ...
          path.write_bytes(obj.data)
  ```
- **Counterevidence checked**:
  - The temp dir is private (`dulwich/filter_branch.py:179`), but escaping names never land in it.
  - Nothing on fetch calls `Pack.check` or `Tree.check`.
  - Only CLI `--tree-filter` runs are affected.
  - The planted commit can sit deep in history, so normal checkout never meets it.
- **Would change the grade**:
  - Critical if planted trees reach users through common channels without fsck. Git's `transfer.fsckObjects` is off by default; a forge that fscks pushes closes the pull-request route.
  - On Linux, `/proc/self/cwd/.git/config` gives code execution via `core.fsmonitor` on the next `git status`. On macOS the attacker has to guess a home path.
- **Fix**: before `dulwich/cli.py:6361`, raise on any entry for which `validate_path(entry.path)` (`dulwich/index.py:2171`) is false. **Test**: rewriting a branch whose old commit's root tree holds a blob named `../escape` (built without `Tree.check`) with `--tree-filter true` fails and creates no `escape` file beside the temp dir. An ordinary tree still round-trips.

### [Low] Another local user on a shared Linux `/tmp` can read every path and blob SHA of each rewritten tree from the temp index, or make the run fail: `dulwich/filter_branch.py:206`

- **Class**: insecure temporary file (CWE-377) · **Confidence**: medium · **Lens**: L11
- **Attacker**: another local account on the same host, which can list a shared `/tmp`.
- **Path**:
  1. `dulwich/filter_branch.py:206` creates a 0600 `NamedTemporaryFile(delete=False)` in the default temp dir. Its name is visible in the listing.
  2. `dulwich/filter_branch.py:224` writes the index through `Index.write`, which uses mask 0o644 (`dulwich/index.py:1196-1197`). `dulwich/file.py:226-230` creates `<name>.lock` with that mask, and the lock then replaces the 0600 file.
  3. The 0644 index stays readable while the user's filter runs (`:226`), until `:234` unlinks it.
  4. Pre-creating `<name>.lock` before `:224` raises `FileLocked` and aborts the run. Pre-creating it after `:224` makes a git-based index filter fail, so the unfiltered index is read back (`:227-229`), and the CLI reports this only after refs have moved (`dulwich/cli.py:6511`).
- **Root cause**: temp files must stay private to the user (threat-model invariant I5). This module puts a git-written index in a shared directory, not a private one.
- **Evidence**: `dulwich/filter_branch.py:206-210`:
  ```python
  with tempfile.NamedTemporaryFile(delete=False) as tmp_index:
      tmp_index_path = tmp_index.name

  try:
      index = Index(tmp_index_path, read=False)
  ```
- **Counterevidence checked**:
  - `O_EXCL` blocks symlink planting, and the sticky bit on `/tmp` stops swapping the file, so no content can be injected.
  - Blob contents are not exposed.
  - macOS `$TMPDIR` is per-user 0700.
- **Would change the grade**: applies only to multi-user Linux hosts with `TMPDIR` unset and umask 022. Sensitive file names raise it.
- **Fix**: create the index inside a private `tempfile.mkdtemp()` directory and remove that directory in `finally`. **Test**: inside an `index_filter` callback, the index file and its parent directory grant no group or other permissions (today the file is 0644 in `/tmp`).

## Coverage

- Diff mode, base `main`, merge-base `6b36aff`. The one file in scope, `dulwich/filter_branch.py`, is added; it is absent on `main`.
- Threat model: dulwich is a local Git library and CLI. This change adds the engine behind `porcelain.filter_branch` and `dulwich filter-branch`, both of which failed on import before it.
  - Attackers: authors of history the user rewrites, and other local users on a shared host.
  - Boundaries that mattered: object-store names to filesystem writes, tag names to ref writes, and the shared temp dir.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - An identity tag-name filter leaves tags on old commits (`dulwich/filter_branch.py:489`, `:516`). This is a correctness gap with no attacker input, and old tips stay in `refs/original` anyway.
  - Copied `gpgsig`/`mergetag` (`dulwich/filter_branch.py:350-353`): verification runs over the new payload (`dulwich/objects.py:2150-2159`), so it fails rather than passes. There is no forgery.
  - A CLI filter failure still moves refs (`dulwich/cli.py:6511`). It is reported with exit 1 and the originals are kept. The attacker variant is folded into the Low finding.
  - The tag-name filter renames every tag and can overwrite one (`dulwich/filter_branch.py:484-487`, `:504`). The output names come from the trusted caller's filter.
  - RecursionError past roughly 1,000 commits (`dulwich/filter_branch.py:263-264`): any long history triggers it, refs are untouched, and there is no shared service.
  - Tag names escaping `refs/tags` (`dulwich/filter_branch.py:504`, `:517`): `local_tag_name` forces the prefix (`dulwich/refs.py:1572-1574`), and `check_ref_format` rejects `..` (`dulwich/refs.py:136`).
  - Clobbering `refs/original` backups (`dulwich/filter_branch.py:422-429`): refused unless `force` is set, matching git's `-f`. The CLI adds its own check (`dulwich/cli.py:6474`).
- Process notes:
  - One independent auditor and one fresh-context validator ran, in a single pass. I investigated lenses L3, L8, L10 and L11 in my own context.
  - The two findings have different attackers, and neither supplies what the other needs, so nothing chains.
  - No repository text addressed reviewers.
