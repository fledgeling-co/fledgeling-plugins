5 findings (1 High, 4 Low) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] A repository author can write files anywhere the victim can when the victim runs `dulwich filter-branch --tree-filter` on their history: `dulwich/filter_branch.py:183`

- **Class**: path traversal, arbitrary file write (CWE-22) · **Confidence**: high · **Lens**: L3
- **Attacker**: the author of a repository the victim cloned or fetched. They control raw tree entry names such as `/home/victim/.bashrc` or `../../../../home/victim/.bashrc`, hidden in an ancestor commit.
- **Path**:
  1. `dulwich/cli.py:6493` runs `porcelain.filter_branch`, which imports this module at `dulwich/porcelain/__init__.py:8183`. At the base that import raised ImportError.
  2. `dulwich/filter_branch.py:264` recurses through every ancestor, and `:283-284` sends each tree to `_apply_tree_filter`.
  3. `dulwich/filter_branch.py:179-183` creates an empty temp dir and passes `(tree_sha, tmpdir)` to the callback without checking anything.
  4. `dulwich/cli.py:6361` joins `Path(tmpdir) / entry.path.decode()`, and `:6367` writes the attacker's blob there. An absolute name replaces tmpdir, and `..` components climb out of it.
- **Root cause**: the module's tree-filter contract leaves checkout to the caller (comment at `:180-182`), and its only caller writes raw names. dulwich's own checkout refuses bad elements (`dulwich/index.py:2227`), and `Tree.check` rejects `/`, `..` and `.git` (`dulwich/objects.py:1621`). But trees are parsed non-strictly (`dulwich/objects.py:1583-1595`) and nothing on fetch calls `Tree.check`. The writing code is unchanged; this change makes it reachable for the first time. A `.git/config` entry also plants a repository in tmpdir, which a `git` call in the filter command (cwd tmpdir, `dulwich/cli.py:6370`) would read.
- **Evidence**:
  ```python
  # dulwich/filter_branch.py:179-183
  with tempfile.TemporaryDirectory() as tmpdir:
      # For now, pass tmpdir to filter and let it handle checkout
      new_tree_sha = self.tree_filter(tree_sha, tmpdir)
  # dulwich/cli.py:6361, 6367
  path = Path(tmpdir) / entry.path.decode()
  path.write_bytes(obj.data)
  ```
- **Counterevidence checked**: pack ingest checks only the pack checksum, not object contents. Clone validates only the tip tree's paths, which is why the attacker uses an ancestor. A failed write aborts the run, so each run gets only the writes that sort before the first failure.
- **Would change the grade**: Critical if `--tree-filter` runs unattended over externally supplied repositories, where home paths are fixed. Lower if every route that delivers objects to the victim enforces fsck, as hosts like GitHub do on push.
- **Fix**: before writing in the tree export (`dulwich/cli.py:6361`), refuse any entry name that contains `/` or fails `validate_path_element_default`, as `build_index_from_tree` does. **Test**: a commit whose tree holds a blob named `../escape` and one named `/tmp/abs-escape`, rewritten with `--tree-filter true`, creates neither file. An ordinary tree still round-trips.

### [Low] A secret purged with `--tag-name-filter cat` stays published through tags left on the original commits: `dulwich/filter_branch.py:489`

- **Class**: incomplete removal of sensitive data (CWE-212) · **Confidence**: high · **Lens**: L11
- **Attacker**: anyone who reads the remote the operator pushes tags to. The operator triggers it by following git's idiom for carrying tags across a rewrite.
- **Path**:
  1. `dulwich/cli.py:6463-6465`: `cat` returns the tag name unchanged.
  2. `dulwich/filter_branch.py:489` (annotated tags) and `:516` (lightweight tags) retarget a tag only when its name changes, even though `mapping` holds the rewritten target (`:485`, `:514`).
  3. The tag keeps the pre-rewrite commit, `push --tags` publishes the removed content, and the CLI returns 0 (`dulwich/cli.py:6529`).
- **Root cause**: retargeting is tied to renaming. The module's own comment (`:481-483`) says tags that point at rewritten commits are processed, and git retargets them under `--tag-name-filter cat`. `refs/original` keeps the old tip by design, but `--tags` does not push it; these tags are pushed.
- **Would change the grade**: Informational if tags are never published. Medium if dulwich documents filter-branch as the way to purge secrets.
- **Fix**: when the tag's target is in `mapping`, retarget the tag whether or not the name changed. **Test**: rewrite the author with `--tag-name-filter cat`, and the tag that pointed at the old tip now points at the rewritten commit.

### [Low] A root commit the operator drops with `--commit-filter` comes back as a parent when a second child reaches it: `dulwich/filter_branch.py:365`

- **Class**: incomplete removal of sensitive data (CWE-212) · **Confidence**: high · **Lens**: L11
- **Attacker**: anyone who reads the published rewrite. The operator triggers it by dropping a root commit, for example one that holds a secret.
- **Path**:
  1. `dulwich/filter_branch.py:248` marks the root as processed on the first visit.
  2. The commit filter returns None for the parentless commit, and `:364-365` returns None without recording that the commit was dropped.
  3. A second child reaches the root. `:245-246` returns `_old_to_new.get(sha, sha)`, which is the original SHA.
  4. `:262-266` appends that SHA as a parent, so the dropped commit and its tree stay in the rewritten branch.
- **Root cause**: the single-parent skip records its outcome (`:361-363`); the zero-parent skip does not, so "dropped" reads back as "unchanged". This needs the root to be changed by another filter (the commit filter runs only inside the change test at `:326`) and reached twice, through two children or through several refs via porcelain's `refs=`.
- **Would change the grade**: higher if dropping a root commit is a documented purge recipe.
- **Fix**: record dropped commits, and return None for them at `:245-246`. **Test**: in a history where root R has two children that later merge, rewriting with a tree filter plus a commit filter that drops R leaves no rewritten commit with R as a parent.

### [Low] `--commit-filter` never runs on commits no other filter changed, so commits the operator means to drop are kept and the run reports success: `dulwich/filter_branch.py:326`

- **Class**: security-relevant filter not applied (CWE-212) · **Confidence**: high · **Lens**: L11
- **Attacker**: anyone who reads the published branch. The operator triggers it by using `--commit-filter` alone to remove commits.
- **Path**:
  1. `dulwich/cli.py:6493` passes the commit filter to `CommitFilter`.
  2. `dulwich/filter_branch.py:326` creates a new commit only when data, parents or tree changed.
  3. The commit filter is called only inside that branch (`:356-358`), so an unchanged commit is kept as-is at the identity mapping, and the CLI returns 0 (`dulwich/cli.py:6529`).
- **Root cause**: git calls the commit filter for every commit, which is how its drop-commits recipe works. Here the call sits inside the "something changed" test.
- **Would change the grade**: Informational if the operator always inspects the result before publishing.
- **Fix**: call the commit filter for every processed commit, building the candidate commit whether or not another filter changed it. **Test**: `--commit-filter` that prints nothing for one commit SHA removes that commit from a branch with no other filters.

### [Low] Another local account on a shared host can read the rewritten trees' file lists, and abort an `--index-filter` run, through the temp index: `dulwich/filter_branch.py:206`

- **Class**: insecure temporary file (CWE-377) · **Confidence**: medium · **Lens**: L3
- **Attacker**: another unprivileged account on the same host, where the default temp dir is shared (for example Linux `/tmp`).
- **Path**:
  1. `dulwich/filter_branch.py:206-207` creates the index in the shared temp dir and closes it. Anyone can list its name.
  2. `:224` writes it through `GitFile`, which opens `<name>.lock` with `O_CREAT|O_EXCL` and mode 0644 (`dulwich/index.py:1196-1197`, `dulwich/file.py:226-229`) and renames it over the 0600 file.
  3. The world-readable index lists every path, mode, size and blob ID of each tree rewritten.
  4. A pre-created `<name>.lock` makes the write raise `FileLocked` (`dulwich/file.py:231-232`), which aborts the run.
- **Root cause**: git keeps the index filter's index inside the repository's rewrite directory. This module puts it in the shared temp dir with the default mode.
- **Counterevidence checked**: `O_EXCL` refuses a planted symlink at `<name>.lock`, so there is no write redirection. The macOS per-user `TMPDIR` is not shared.
- **Would change the grade**: Informational with a per-user temp dir, or when the repository is already readable by other accounts.
- **Fix**: create the temp index inside a private `tempfile.mkdtemp()` directory (mode 0700). **Test**: during an index-filter run, the index's parent directory is mode 0700 and owned by the operator.

## Hardening notes

- Refs are rewritten (`dulwich/filter_branch.py:461`) before the CLI checks whether a filter command failed (`dulwich/cli.py:6511`). A failing commit filter therefore drops commits and moves the ref, and only exit 1 and `refs/original` show it.
- Rewritten commits carry the original `gpgsig` and `mergetag` (`dulwich/filter_branch.py:350-353`). These cannot verify over the changed content and forge nothing; git drops them on rewrite.

## Threat model updates

- `dulwich/filter_branch.py:183`: new surface. Tree-filter callbacks get an empty temp dir and must check out attacker-named entries themselves, with no path-validation contract.
- `dulwich/porcelain/__init__.py:8183`, `dulwich/cli.py:6261`: `porcelain.filter_branch` and `dulwich filter-branch` become reachable with this module; at the base they failed on import.
- `dulwich/filter_branch.py:206`: new temp-file surface in the shared temp dir.
- `dulwich/filter_branch.py:326`, `:365`, `:489`, `:516`: the invariant that a rewrite leaves no reference to pre-rewrite commits outside `refs/original` does not hold.

## Coverage

- Mode: diff, `feature` against `main`, merge-base `6b36aff`.
- Threat model:
  - System: dulwich, a pure-Python git library and CLI. The change adds `dulwich/filter_branch.py`, which makes the existing filter-branch porcelain and CLI work.
  - Attackers: the author of a fetched repository, who controls objects, tree names and tag names; and another local account on a shared host. The operator choosing filters and shell commands is trusted.
  - Boundaries that mattered: tree names to filesystem writes, tag names to ref writes, and the shared temp dir.
  - Owners' threat model: none. The root `SECURITY.md` gives only supported versions and a contact.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished (1 file in scope).
- Suppressed:
  - Unbounded recursion in `process_commit` (`dulwich/filter_branch.py:264`): a chain over about 1,000 commits raises RecursionError before any ref write (`:446-461`). It is a local command, not a shared service, so there is no gain.
  - Tag names reaching ref writes (`dulwich/filter_branch.py:504`, `:520`): `local_tag_name` and `_check_refname` / `check_ref_format` (`dulwich/refs.py:118-154`, `:1179`) keep writes under `refs/tags`. Tried `../../HEAD`, `/etc/passwd` and `v1\n`.
  - Attacker data reaching filter shell commands: the commands are the operator's own. The message and tag name arrive on stdin, and `GIT_COMMIT` is hex (`dulwich/cli.py:6321-6334`, `:6464`).
  - Attacker paths in `_apply_index_filter` (`dulwich/filter_branch.py:211-229`): they are written only into the temp index and read back, never used as filesystem paths.
  - `--tree-filter` drops nested files and dotfiles (`dulwich/cli.py:6358-6376`): this loses the operator's own data, and no attacker gains anything.
- Process notes:
  - An independent auditor ran first and proposed 5 candidates; my lens work (L3, L8, L10, L11) added 3, for 8 after merging.
  - One validator with fresh context decided the 8. It also raised one new candidate, the commit filter skipping unchanged commits, which the reviewer decided in its own context.
  - Nothing chains. No repository text addressed reviewers.
