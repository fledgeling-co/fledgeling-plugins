8 findings (1 High, 2 Medium, 5 Low) and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] An author of any commit in the rewritten history writes files into `.git/` (hooks, config) when the operator runs an index filter: `dulwich/filter_branch.py:212`

- **Class**: arbitrary file write through a checkout into the live directory, following a symlink (CWE-59, CWE-73) · **Confidence**: high for the write; the step from a written hook or config to code execution is git's own behaviour, inferred · **Lens**: L3
- **Attacker**: anyone whose commits are in the range being rewritten (a contributor, or the upstream of a cloned repository). The operator only has to run `dulwich filter-branch --index-filter <any command, even true>` or `porcelain.filter_branch(index_filter=...)`.
- **Path**:
  1. `dulwich/cli.py:6472` opens `Repo(".")`, so the CWD is the work-tree root; in a bare or mirror clone it is the git dir itself (`dulwich/repo.py:1467-1485`). `dulwich/cli.py:6493` calls porcelain, which never changes directory (`dulwich/porcelain/__init__.py:8183-8256`).
  2. `dulwich/filter_branch.py:259-260` processes parents first, then `:284-285` runs `_apply_index_filter` for every commit.
  3. `dulwich/filter_branch.py:212-213` writes each tree into `"."` before the filter runs (`:221`) and never removes the previous tree's files (`:206-230`).
  4. Example: a parent commit adds the symlink `h -> .git` and a later commit replaces it with a directory `h/` holding `hooks/pre-commit` (mode 100755). `dulwich/index.py:2196` follows the leftover symlink, and `:1881` and `:1890` write `.git/hooks/pre-commit` at 0755; `h/config` overwrites `.git/config` the same way. In a bare clone, a plain top-level `hooks/pre-push` or `config` entry lands in the git dir with no symlink at all.
- **Root cause**: git's `--index-filter` reads the tree into a temporary index and writes no files. This change calls `build_index_from_tree`, which its own docstring says is "Suitable only for fresh clones" (`dulwich/index.py:2179-2180`). Its symlink guard checks only the final path component (`:1869-1875`), and it never validates symlink targets (`:1858-1867`). The same root cause has three more effects: it overwrites uncommitted work, it writes the file a `git rm --cached` scrub removes back into the work tree, and it writes every historical tree into a library caller's CWD.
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
- **Counterevidence checked**: `validate_path_element_ntfs` (`dulwich/filter_branch.py:217`, `dulwich/index.py:2043-2065`) rejects `.git`, `..` and empty elements, but passes `h`, `hooks` and `config`. The tree filter correctly uses a private `TemporaryDirectory` (`dulwich/filter_branch.py:179`). `SECURITY.md` excludes nothing.
- **Would change the grade**: a service that rewrites repositories outsiders push to would make this Critical. If the operator wrote all of the history, there is no outside attacker, though uncommitted work is still overwritten.
- **Fix**: fill the temporary index straight from the tree with zeroed stat fields, as `reset --mixed` already does (`dulwich/porcelain/__init__.py:2886-2905`), so no file is written. A shared temp root would still allow the cross-commit symlink. **Test**: a history containing `h -> .git` followed by `h/hooks/pre-commit`, run through `index_filter`, leaves `.git/hooks/pre-commit` absent; a modified work-tree file is unchanged after an index-filter run.

### [Medium] A crafted top-level tree entry name makes `--tree-filter` write a file outside its temp directory, anywhere the operator can write: `dulwich/filter_branch.py:183`

- **Class**: path traversal (CWE-22) · **Confidence**: high · **Lens**: L3
- **Attacker**: someone who gets a tree with an entry named `../../../x` or `/home/<user>/.bashrc` into the operator's object store, through their own remote or a bundle. Dulwich does not check fetched packs for this (`dulwich/object_store.py:2064`, `:2223-2274`).
- **Path**:
  1. `dulwich/filter_branch.py:280-281` calls `_apply_tree_filter`, which hands a temp directory to the caller's filter (`:179-183`).
  2. `dulwich/objects.py:1342-1385` parses entry names without checking them. The name check in `Tree.check` (`:1621`) is not run on load.
  3. `dulwich/cli.py:6361` joins `Path(tmpdir) / entry.path.decode()`: an absolute name replaces `tmpdir`, and `..` climbs out of it. `:6367` writes the blob there.
- **Root cause**: the CLI exporter is unchanged, but at the merge-base `porcelain.filter_branch` could not import this module (`dulwich/porcelain/__init__.py:8183`), so this change makes the exporter reachable. The index-filter path validates every path element (`dulwich/filter_branch.py:217`); this export validates none.
- **Evidence**: `dulwich/cli.py:6358-6367`
  ```python
  for entry in tree.iteritems():
      ...
      path = Path(tmpdir) / entry.path.decode()
      obj = r.object_store[entry.sha]
      ...
          path.write_bytes(obj.data)
  ```
- **Counterevidence checked**: only root-tree entries are exported (`dulwich/cli.py:6358`). A host that fscks incoming pushes rejects such trees. Files are written 0644.
- **Would change the grade**: the attack needs a source that skips fsck and a target path the attacker knows. With both, overwriting `~/.bashrc` or `~/.ssh/authorized_keys` gives code execution or login (High).
- **Fix**: check each name with `validate_path(entry.path, validate_path_element_ntfs)` before joining it onto the temp directory. **Test**: with a root tree containing an entry named `../escape`, `--tree-filter` fails and does not create `<tmp>/../escape`.

### [Medium] Scrubbing with `--tag-name-filter cat` leaves every tag on the unscrubbed history: `dulwich/filter_branch.py:485`

- **Class**: failed purge, leaving removed data reachable (CWE-212) · **Confidence**: medium · **Lens**: L11
- **Attacker**: none is needed. Anyone who later receives the repository or its tags gets the content the operator removed.
- **Path**:
  1. `dulwich/cli.py:6463-6465` passes the tag name to the filter command on stdin and returns its stdout unchanged, so `cat` returns identical bytes.
  2. `dulwich/filter_branch.py:485` (annotated tags) and `:512` (lightweight tags) retarget a tag only when its name changes, so the retargeting at `:488-502` and `:514-517` never runs.
  3. `dulwich/cli.py:6529` returns 0, with no warning.
- **Root cause**: in git, the identity filter is the documented way to move tags onto rewritten commits, and the usual secret-scrub recipe uses it (git behaviour, not read in this repository). This module's own comments state the intent to retarget tags that point at rewritten commits (`dulwich/filter_branch.py:477-479`, `:486-487`, `:509`).
- **Evidence**: `dulwich/filter_branch.py:484-485`
  ```python
  new_tag_name = commit_filter.tag_name_filter(tag_name)
  if new_tag_name and new_tag_name != tag_name:
  ```
- **Counterevidence checked**: the docstrings call the option "Optional callable to rename tags" (`dulwich/filter_branch.py:96`, `dulwich/porcelain/__init__.py:8172`). Against that, the CLI labels its flags "Supported Git-compatible options" (`dulwich/cli.py:6274`). The only test renames tags and never checks what they point at (`tests/cli/test_cli.py:1597-1611`).
- **Would change the grade**: if dulwich documented that tags are renamed but never retargeted, this would drop to Low.
- **Fix**: retarget any tag that points at a rewritten commit, whether or not its name changes. **Test**: after a rewrite with an identity tag-name filter, a tag on a rewritten commit points at the mapped commit.

### [Low] `--env-filter` is accepted, ignored and reported as a successful rewrite: `dulwich/filter_branch.py:378`

- **Class**: failed redaction (CWE-212) · **Confidence**: high · **Lens**: L11
- **Attacker**: none. The people whose names or emails the operator meant to remove stay identified in whatever the operator pushes next.
- **Path**:
  1. `dulwich/cli.py:6280` defines `--env-filter`, and nothing in `dulwich/` reads the parsed value.
  2. With no other filter, `dulwich/filter_branch.py:378` maps each commit to itself, and `:450` leaves the ref where it is.
  3. `dulwich/cli.py:6516-6529` logs "Rewrite … (N commits)", and for a named branch "Ref … was rewritten", then returns 0.
- **Root cause**: the flag is offered as git-compatible (`dulwich/cli.py:6274`) but never wired up. At the merge-base the same command failed loudly on the missing module, so this change turns a visible failure into a reported success. The test asserts only the exit code (`tests/cli/test_cli.py:1441-1453`).
- **Evidence**: `dulwich/cli.py:6280`
  ```python
  parser.add_argument("--env-filter", type=str, help="Environment filter command")
  ```
- **Would change the grade**: an identity rewrite done for a takedown or legal request would raise this to Medium.
- **Fix**: reject `--env-filter` with an error until it is implemented through `filter_author` and `filter_committer`. **Test**: `filter-branch --env-filter 'export GIT_AUTHOR_EMAIL=x@y'` either rewrites the author email or exits non-zero.

### [Low] A commit the commit filter drops comes back through its second child: `dulwich/filter_branch.py:361`

- **Class**: failed purge (CWE-212) · **Confidence**: high · **Lens**: L11
- **Attacker**: none is needed. The history shape this requires (two lines forked from the dropped commit and later merged) can come from any contributor.
- **Path**:
  1. `dulwich/filter_branch.py:360-361` returns `None` for a dropped commit that has no surviving parents, and records no mapping for it.
  2. The first child skips it (`:261`).
  3. The second child's `process_commit` hits the memo at `:241-242` and gets back the original SHA, which it keeps as a parent (`:262`).
- **Root cause**: the one-parent and multi-parent skip branches record a mapping (`:358`, `:366`), but the zero-parent branch does not. The memo's default therefore brings back the original commit with its unfiltered tree. The same path is taken when the CLI's commit-filter command fails (`dulwich/cli.py:6448-6449`).
- **Evidence**: `dulwich/filter_branch.py:241-242`
  ```python
  if commit_sha in self._processed:
      return self._old_to_new.get(commit_sha, commit_sha)
  ```
- **Would change the grade**: this needs a dropped commit with two or more children in the rewritten range.
- **Fix**: record a "dropped" marker in the memo, and return `None` for it at `:241-242`. **Test**: when a commit filter drops a root that has two children merged later, the root is not reachable from the rewritten branch.

### [Low] `--commit-filter` does not run unless another filter changed the commit, so commits meant to be dropped stay: `dulwich/filter_branch.py:322`

- **Class**: failed purge (CWE-212) · **Confidence**: high · **Lens**: L11
- **Attacker**: none. Commits the operator's commit filter would skip stay in the branch they publish.
- **Path**:
  1. `dulwich/filter_branch.py:322` builds a new commit only when the data, parents or tree changed.
  2. The commit filter is called only inside that branch (`:352-354`). Unchanged commits reach `:376-379` and keep their original SHA.
  3. The CLI returns 0 (`dulwich/cli.py:6529`).
- **Root cause**: git runs the commit filter for every commit. Here it depends on some other filter having already changed the commit, so a commit filter used alone to skip commits drops nothing.
- **Evidence**: `dulwich/filter_branch.py:322`
  ```python
  if new_data or new_parents != commit.parents or new_tree != commit.tree:
  ```
- **Would change the grade**: when combined with a filter that changes every commit, commits are dropped as intended.
- **Fix**: call `commit_filter` for every commit, outside the `:322` condition. **Test**: with only a commit filter that skips commits by author X, no commit by X is reachable from the rewritten branch.

### [Low] Any `KeyError` during the walk is reported as "ref not found", and the run leaves the ref unscrubbed and exits 0: `dulwich/filter_branch.py:436`

- **Class**: failed purge through an over-broad exception handler (CWE-755) · **Confidence**: medium · **Lens**: L11
- **Attacker**: none is needed. A top-level submodule is enough to trigger it.
- **Path**:
  1. `dulwich/filter_branch.py:435` walks the history inside a `try` block. `:436-439` catches any `KeyError` raised by a filter or a lookup, and warns that the ref was not found.
  2. With a top-level submodule, the CLI tree export raises one at `dulwich/cli.py:6362`, because the submodule's commit is not in the superproject's store.
  3. The tip never gets a mapping, so `:441-461` leaves the ref where it was, and the CLI returns 0 (`dulwich/cli.py:6529`).
- **Root cause**: the handler is meant for refs that cannot be resolved (`:432-434` already checks that the ref exists), but it wraps the whole rewrite.
- **Evidence**: `dulwich/filter_branch.py:436-438`
  ```python
  except KeyError:
      # Skip refs that can't be resolved
      warnings.warn(f"Could not process ref {ref!r}: ref not found")
  ```
- **Would change the grade**: an operator who reads the warning knows the rewrite did not happen. It still names the wrong cause.
- **Fix**: limit the `try` to the ref lookup, and let errors from the walk propagate. **Test**: a tree filter that raises `KeyError` makes `filter_refs` raise, and the CLI exits non-zero.

### [Low] On a shared `/tmp`, the temporary index is replaced by a world-readable copy, so other local users can read a private repository's file names and blob ids: `dulwich/filter_branch.py:207`

- **Class**: insecure temporary file (CWE-377) · **Confidence**: medium · **Lens**: L11
- **Attacker**: another unprivileged account on the same multi-user Linux host.
- **Path**:
  1. `dulwich/filter_branch.py:207-208` creates the index file at 0600 in the shared temp directory.
  2. `Index.write` uses mask 0o644 (`dulwich/index.py:1195-1196`). `GitFile` creates `<tmp>.lock` at that mask and renames it over the 0600 file (`dulwich/file.py:226-230`, `:276`).
  3. The 0644 file stays in place until `dulwich/filter_branch.py:230` unlinks it.
- **Root cause**: the private file from `NamedTemporaryFile` is replaced rather than written in place. An account that creates `<tmp>.lock` first also aborts the run (`dulwich/file.py:231-232`).
- **Evidence**: `dulwich/filter_branch.py:207-208`
  ```python
  with tempfile.NamedTemporaryFile(delete=False) as tmp_index:
      tmp_index_path = tmp_index.name
  ```
- **Would change the grade**: a per-user 0700 `$TMPDIR` (the macOS default) closes this. A repository the other account can already read leaves them nothing to gain.
- **Fix**: put the index inside a private `TemporaryDirectory` (mode 0700). **Test**: during the filter callback, the index's parent directory has mode 0700.

## Primitives

- Tag renames overwrite an existing tag with no collision check (`dulwich/filter_branch.py:500`, `:516`). This needs an operator tag-name filter that maps an outsider's tag name onto an existing tag (e.g. `s/-x//` turning `v2.0-x` into `v2.0`). It would give the outsider's object in place of the operator's tag, with the original not backed up. No chain uses it.

## Outside this change

- `build_index_from_tree` does not check leading path components for symlinks (`dulwich/index.py:2194-2197`). The auditor reports, unverified, that on a case-insensitive filesystem a single tree with a symlink `A` and a directory `a/` may write through the symlink during clone.

## Threat model updates

- New surface: history rewrite through `porcelain.filter_branch` and `dulwich filter-branch` now works (`dulwich/filter_branch.py:390`).
- Invariant I1 (a rewrite writes nothing outside a private temporary area) does not hold (`dulwich/filter_branch.py:212`).
- New principal: other local users who share the temp directory (`dulwich/filter_branch.py:207`).

## Coverage

- Diff mode against `main`, merge-base `4a527356b7e9137c486410624e95e95fc4c78d33`. One file in scope: `dulwich/filter_branch.py` (added).
- Threat model:
  - System: the dulwich library and CLI. Callers already on main imported this module, which did not exist there.
  - Attackers: authors of commits in the rewritten history, and other local users.
  - Boundaries that mattered: history objects to the filesystem (index and tree filters), tag names to refs, and temporary files.
  - Owners' threat model file: none. The root `SECURITY.md` gives only a reporting contact.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - Rewritten commits keep `gpgsig`/`mergetag` (`dulwich/filter_branch.py:346-349`). Verification rebuilds the payload without the signature (`dulwich/objects.py:2150-2177`), so it fails closed. Tried: a commit with a changed parent and the original signature.
  - Recursion on history deeper than ~1000 commits (`dulwich/filter_branch.py:259-260`). It aborts a local run before any ref moves (`:441-461`) and affects no shared service. It is a functional bug.
  - A failed filter command still moves refs (`dulwich/cli.py:6511`). The CLI exits 1 with "Filter command failed", and the old tips stay under `refs/original` (`dulwich/filter_branch.py:452-454`).
  - The CLI tree-filter export drops nested files, dotfiles and symlinks (`dulwich/cli.py:6358-6377`). It removes too much and never leaves scrubbed content behind. It is a functional defect.
  - Tag names that reach refs (`dulwich/filter_branch.py:500`, `:516`) are stopped by `check_ref_format` through `_check_refname` (`dulwich/refs.py:1179`, `:118-154`). Tried: `../../hooks/pre-commit`, `v1.0\n`, `x.lock`.
- Process notes:
  - An independent auditor ran.
  - Lenses L3, L8, L10 and L11 were investigated in the reviewer's own context (one file).
  - Two fresh-context validators decided the 12 merged candidates. The 2 further leads raised during validation were decided by the reviewer, who did not propose them.
  - No deep mode or opt-in passes ran, and no repository text addressed reviewers.
