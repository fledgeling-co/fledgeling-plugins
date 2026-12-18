6 findings (2 High, 4 Low) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] A history author plants a symlink that makes `--index-filter` write their file into `.git/hooks`, `.git/config` or any user-writable path, giving code execution: `dulwich/filter_branch.py:212`

- **Class**: link following into a path outside the checkout (CWE-59) · **Confidence**: high · **Lens**: L3
- **Attacker**: the author of commits in a repository the victim later rewrites with an index filter, such as a third-party clone being purged of a file. They control tree entries, symlink targets, blob bytes and modes.
- **Path**:
  1. `dulwich/cli.py:6403-6407` wraps `--index-filter`, and `dulwich/cli.py:6493` calls `porcelain.filter_branch` with the process CWD at the repository root (`dulwich/cli.py:6472`).
  2. `dulwich/filter_branch.py:259-262` rewrites parents first, then `dulwich/filter_branch.py:285` runs `_apply_index_filter` on each tree.
  3. `dulwich/filter_branch.py:212-218` checks every tree out into `"."` and never clears it between trees. A parent tree's `x` (a symlink to `.git`) is created by `dulwich/index.py:1858-1867`.
  4. The child tree's `x/hooks/pre-commit` (mode 100755) passes `validate_path`, which checks names only (`dulwich/index.py:2192`). `dulwich/index.py:2196` follows `./x`. The leaf-only guard at `dulwich/index.py:1869-1875` lets `dulwich/index.py:1881` write `.git/hooks/pre-commit`, and `dulwich/index.py:1890` makes it executable.
- **Root cause**: git's `--index-filter` never checks files out. This one does a full checkout into the live working directory, tree after tree, against `build_index_from_tree`'s own "suitable only for fresh clones" note (`dulwich/index.py:2179-2180`). The same call overwrites uncommitted work-tree files. It also leaves every historical file in the work tree, including the ones the filter is purging.
- **Evidence**: `dulwich/filter_branch.py:212-218`
  ```python
  build_index_from_tree(
      ".",
      tmp_index_path,
      self.object_store,
      tree_sha,
      validate_path_element=validate_path_element_ntfs,
  )
  ```
- **Counterevidence checked**: the NTFS validator rejects `.git`, `..` and absolute names (`dulwich/index.py:2043-2066`), and leaf symlinks are replaced (`dulwich/index.py:1869-1875`). Nothing checks a symlinked parent or a symlink's target.
- **Would change the grade**: Critical if a service calls `porcelain.filter_branch(index_filter=...)` on repositories outsiders supply. The outsider would then trigger it, and plain blob writes into the service's CWD would already replace its files.
- **Fix**: build the temporary index straight from `iter_tree_contents` entries with zeroed stat fields and `write()` it, with no checkout, as git's `read-tree` does. **Test**: rewrite a two-commit history (parent has `x -> .git`, child has `x/hooks/pre-commit`) with a no-op index filter. `.git/hooks/pre-commit` stays absent and the work tree is byte-identical before and after.

### [High] A history author's tree entry with an absolute or `../` name makes `dulwich filter-branch --tree-filter` write their blob outside the temp directory: `dulwich/filter_branch.py:183`

- **Class**: path traversal (CWE-22) · **Confidence**: medium · **Lens**: L3
- **Attacker**: the author of a repository the victim fetches without per-object fsck (an attacker-hosted remote or a bundle) and then rewrites with `--tree-filter`. They control top-level tree entry names and blob bytes.
- **Path**:
  1. On base, `dulwich/porcelain/__init__.py:8183` imports the missing `dulwich.filter_branch`, so the CLI tree filter could not run. This change makes it live.
  2. `dulwich/filter_branch.py:179-183` hands each untrusted tree and an empty temp dir to the callback, with no checkout and no path validation.
  3. `dulwich/cli.py:6361` joins the raw entry name onto the temp dir. An absolute name replaces the base, and `..` climbs out.
  4. `dulwich/cli.py:6367` writes the blob there. On Linux, `/proc/self/cwd/.git/config` can set a `core.fsmonitor` command that git then runs.
- **Root cause**: `parse_tree` accepts `/` and `..` in entry names; only `Tree.check` rejects them (`dulwich/objects.py:1621`), and nothing on this path calls it. The engine leaves checkout of untrusted trees to its callers and gives them no safe helper. The only shipped caller does it unsafely.
- **Evidence**: `dulwich/filter_branch.py:179-183`, `dulwich/cli.py:6361`
  ```python
  with tempfile.TemporaryDirectory() as tmpdir:
      # We need a proper checkout implementation here
      # For now, pass tmpdir to filter and let it handle checkout
      new_tree_sha = self.tree_filter(tree_sha, tmpdir)
  # cli.py
  path = Path(tmpdir) / entry.path.decode()
  ```
- **Counterevidence checked**: forges that fsck pushes reject such trees, so delivery needs a remote or bundle the attacker controls. Dulwich's fetch verifies the pack checksum, not each object.
- **Would change the grade**: Medium if every fetch path the victim uses runs per-object fsck.
- **Fix**: check each entry with `validate_path(entry.path, validate_path_element_ntfs)` before joining it at `dulwich/cli.py:6361`, and fail the rewrite on the first invalid name. **Test**: a commit whose root tree has an entry `../escape` fails `--tree-filter true` and creates no `../escape`. A normal tree still round-trips.

### [Low] An identity tag-name filter (git's `--tag-name-filter cat` idiom) leaves every tag on the pre-rewrite commits, so purged content stays reachable and is pushed with the tags: `dulwich/filter_branch.py:485`

- **Class**: incomplete removal of sensitive history (CWE-212) · **Confidence**: medium · **Lens**: L11
- **Attacker**: anyone who can read the repository after the operator pushes it with its tags. No attacker input is needed.
- **Path**:
  1. `dulwich/cli.py:6463-6465` returns the filter's stdout, which `cat` leaves equal to the tag name.
  2. `dulwich/filter_branch.py:485` (annotated) and `dulwich/filter_branch.py:512` (lightweight) act only when `new_tag_name != tag_name`, so neither kind of tag moves.
  3. Tags keep pointing at the old commits, which still hold what the index or tree filter removed.
- **Root cause**: git's filter-branch moves a tag to the rewritten commit when the filter returns the same name. Here an unchanged name means "skip".
- **Counterevidence checked**: `refs/original` also keeps the old history by design (`dulwich/filter_branch.py:452-455`), but `push --tags` does not send it. The tags are the separate leak.
- **Would change the grade**: Medium if a documented dulwich purge recipe relies on this filter.
- **Fix**: when a tag's target maps to a different commit in `mapping`, rewrite the tag under the returned name even when that name is unchanged. **Test**: rewriting a branch with `--tag-name-filter cat` moves a tag on a rewritten commit to the new commit.

### [Low] A root commit the commit filter drops comes back into the rewritten history when a second child reaches it: `dulwich/filter_branch.py:242`

- **Class**: incomplete removal of sensitive history (CWE-212) · **Confidence**: high · **Lens**: L11
- **Attacker**: a history author who gives a root commit two children, for example two branches later merged, once the operator drops that root with `commit_filter` because it holds something to purge.
- **Path**:
  1. `dulwich/filter_branch.py:360-361` returns `None` for a dropped parentless commit without recording it; `dulwich/filter_branch.py:248-250` does the same for a missing one.
  2. On a second visit, `dulwich/filter_branch.py:241-242` returns `self._old_to_new.get(commit_sha, commit_sha)`, which is the original id.
  3. `dulwich/filter_branch.py:259-262` makes the dropped commit a parent of the second child, so the commit and its tree stay reachable.
- **Root cause**: a dropped commit is not recorded, so the second lookup cannot tell it from an unchanged one. The one-parent skip path does record its mapping (`dulwich/filter_branch.py:358`).
- **Would change the grade**: Medium if a documented workflow drops root commits to purge content.
- **Fix**: return `self._old_to_new.get(commit_sha)` at line 242. Every kept commit is recorded before `process_commit` returns. **Test**: with root R, children A and B, and merge M, a commit filter that drops R leaves no rewritten commit with R as a parent.

### [Low] A fetched tag whose renamed name collides with an existing tag silently replaces it: `dulwich/filter_branch.py:500`

- **Class**: unchecked overwrite of an existing ref · **Confidence**: medium · **Lens**: outside L1-L11 (ref integrity)
- **Attacker**: the owner of a remote whose tags the victim fetched, when the operator's tag filter maps names many-to-one, for example by stripping a prefix.
- **Path**:
  1. `dulwich/filter_branch.py:466-467` walks every `refs/tags/*` ref, including fetched ones.
  2. The operator's filter maps the attacker's `old-v1.0` to `v1.0` (`dulwich/filter_branch.py:484`).
  3. Three writers create `refs/tags/v1.0` without checking whether it already exists: `dulwich/filter_branch.py:500` for annotated tags, `dulwich/filter_branch.py:516` for lightweight tags, and the rename callback at `dulwich/porcelain/__init__.py:8240`. The legitimate tag ends up on the attacker's commit.
- **Root cause**: the rename never checks its destination; `git fetch` refuses to overwrite an existing tag for exactly this reason.
- **Counterevidence checked**: git filter-branch's `update-ref` also overwrites. That matches upstream behaviour, but the fetched name can still win the collision.
- **Would change the grade**: Medium if a shipped or documented filter maps names outsiders can choose onto existing tags.
- **Fix**: write the renamed tag with `refs.add_if_new` and report a collision instead of overwriting. **Test**: with `v1.0` and `old-v1.0` on different commits and a filter that strips `old-`, `v1.0` keeps its commit and the run reports the clash.

### [Low] Other local users can read every historical path and blob id while an index filter runs, because the temp index is world-readable: `dulwich/filter_branch.py:207`

- **Class**: insecure temporary file permissions (CWE-377) · **Confidence**: high · **Lens**: L11
- **Attacker**: another unprivileged user on the same host, where the temp dir is shared (Linux `/tmp`).
- **Path**:
  1. `dulwich/filter_branch.py:207-208` creates the temp index in the shared temp dir with mode 0600.
  2. `dulwich/filter_branch.py:212-218` writes it through `Index.write`. That opens a `.lock` file with mask 0o644 (`dulwich/index.py:1195-1196`, `dulwich/file.py:226-229`) and renames it over the 0600 file.
  3. Until `dulwich/filter_branch.py:230` deletes the index, any local user can read each tree's paths, blob ids and sizes.
- **Would change the grade**: Informational where the temp dir is per-user (macOS's default is 0700).
- **Fix**: create a private directory with `tempfile.mkdtemp()` and put the index inside it. **Test**: inside the index-filter callback, the index's parent directory has mode 0700.

## Outside this change

- `dulwich/index.py:2196-2197`: `build_index_from_tree` follows symlinked parent directories. On case-insensitive filesystems, one tree (symlink `X` plus `x/f`) can therefore write outside a clone's checkout. git refuses symlinked leading paths.

## Coverage

- Diff mode, `feature` against `main`, merge-base `4a527356b7e9137c486410624e95e95fc4c78d33`.
- Threat model: dulwich is a git library and CLI. The change adds the filter-branch engine behind `porcelain.filter_branch` and `dulwich filter-branch`.
  Attackers: authors of commits, trees and tags in a repository the victim later rewrites. The operator's own filter commands are trusted.
  Boundaries that mattered: tree content to filesystem writes (path validation and symlinks), tag names to ref writes, and temp files.
- Counts: 1 reviewed (`dulwich/filter_branch.py`, read in full), 0 not security-relevant, 0 unfinished.
- Suppressed:
  - Copied `gpgsig`/`mergetag` on rewritten commits (`dulwich/filter_branch.py:346-349`): the signature covers the new payload and fails closed (`dulwich/objects.py:2150-2158`). Stripping both is hardening.
  - Subdirectory filter keeps the whole tree when an object is missing (`dulwich/filter_branch.py:126-131,150-152,276-277`): the kept tree references that missing object, which dulwich cannot fetch.
  - Recursive `process_commit` overflows on history deeper than about 1000 commits (`dulwich/filter_branch.py:259-260`): it affects only the operator's own run, and refs are updated only after the walk (`:441-461`).
- Process notes:
  - An independent auditor and one fresh-context validator ran as subagents, in a single pass (not deep mode).
  - `surfaces.txt` matched no lens. L3, L8, L10 and L11 came from the threat model.
  - No repository text addressed reviewers.
