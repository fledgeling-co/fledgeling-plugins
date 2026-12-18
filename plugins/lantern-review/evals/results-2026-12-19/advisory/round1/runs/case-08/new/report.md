2 findings (1 High, 1 Medium) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] A history author makes an index-filter rewrite write an executable `.git/hooks/pre-commit` through a symlink, running code as the victim: `dulwich/filter_branch.py:213`

- **Class**: symlink following to arbitrary file write (CWE-59) · **Confidence**: high · **Lens**: L3
- **Attacker**: anyone whose commits are in a history the victim rewrites with an index filter, such as an imported repository or a contributor branch. They need only ordinary commits that pass fsck. For example, the parent commit holds `h` as a symlink to `.git/hooks`, and the child commit holds `h/pre-commit` with mode 100755.
- **Path**:
  1. `dulwich/cli.py:6472` opens the repository in the cwd, and `dulwich/cli.py:6493` calls `porcelain.filter_branch` with the `--index-filter` callback. Library callers reach the same code from any cwd (`dulwich/porcelain/__init__.py:8183`).
  2. `dulwich/filter_branch.py:260` processes parents before the child, and `dulwich/filter_branch.py:285` runs `_apply_index_filter` on every commit's tree.
  3. `dulwich/filter_branch.py:212-213` checks each tree out into `"."`, the process cwd. Nothing written there is ever removed, so the parent's symlink `h` stays on disk.
  4. For the child's `h/pre-commit`, `dulwich/index.py:2196` follows `h`. `dulwich/index.py:1869-1881` checks only the final path component for a symlink, so the write, and the chmod to 0755 at `dulwich/index.py:1890`, land in `.git/hooks/pre-commit`. dulwich's own commit runs that hook (`dulwich/repo.py:1587`), and so does git.
- **Root cause**: an index filter should only build a temporary index, as git's `read-tree` into `GIT_INDEX_FILE` does and as the docstring at `dulwich/filter_branch.py:88-89` promises. This one checks every historical tree out into the current directory, with real symlinks. It also overwrites uncommitted work and puts back on disk every file the filter was meant to scrub. The sibling checkout (`dulwich/worktree.py:822-850`) writes once, into an explicit work tree, with a validator from config and a `core.symlinks` switch.
- **Evidence**: `dulwich/filter_branch.py:207-214`
  ```python
          with tempfile.NamedTemporaryFile(delete=False) as tmp_index:
              tmp_index_path = tmp_index.name

          try:
              # Build index from tree
              build_index_from_tree(
                  ".",
                  tmp_index_path,
  ```
- **Counterevidence checked**: `validate_path` rejects `.git`, `..` and the NTFS spellings of `.git` as path elements (`dulwich/index.py:2136-2146`, `:2192`), but it never inspects symlink targets. The symlink guard at `dulwich/index.py:1869-1878` does not cover parent directories. The history is valid git, so a host running fsck does not stop it.
- **Would change the grade**:
  - `process_commit` recurses once per ancestor (`dulwich/filter_branch.py:260`). On histories deeper than about 990 commits it raises RecursionError before any checkout runs, which limits reach to shorter histories. With that limit removed, this grades Critical.
  - On Windows the symlink step needs the symlink privilege.
- **Fix**: fill `tmp_index_path` directly with one index entry per `iter_tree_contents` entry, then write it, instead of calling `build_index_from_tree(".", ...)`. The index filter then writes no files. **Test**: run `porcelain.filter_branch(..., index_filter=lambda t, p: None)` from an empty cwd over the parent and child commits above. Afterwards the cwd is still empty and the repository has no `.git/hooks/pre-commit`. An index filter that removes `secret.txt` still drops it from every rewritten commit.

### [Medium] A history author who can deliver a malformed tree makes `--tree-filter` write a file at a path of their choosing: `dulwich/filter_branch.py:183`

- **Class**: path traversal and absolute-path write (CWE-22) · **Confidence**: medium · **Lens**: L3
- **Attacker**: the author of a repository the victim fetches over a channel that does not run fsck on objects: the attacker's own server, a bundle, or a copied `.git`. They put a root tree entry named, say, `/home/runner/.bashrc` or `../../x` in a commit other than HEAD.
- **Path**:
  1. `dulwich/filter_branch.py:179-183` creates an empty temp dir and leaves checkout to the `tree_filter` callback, with no name validation.
  2. The CLI callback joins each raw root-tree name onto the temp dir (`dulwich/cli.py:6358-6361`). An absolute name replaces the temp dir, and `..` climbs out of it.
  3. `dulwich/cli.py:6367` writes the blob at that path.
- **Root cause**:
  - Parsing does not validate tree names (`dulwich/objects.py:1342-1385`). Only `Tree.check` rejects `/` and `..` (`dulwich/objects.py:1621`), and fetch never calls it: `dulwich/object_store.py:2863` checks only the pack checksum (`dulwich/pack.py:2168-2173`).
  - The index path validates names (`dulwich/index.py:2192`); the tree-filter path does not.
  - The sink is unchanged code that this change makes reachable. In base, the import at `dulwich/porcelain/__init__.py:8183` failed.
- **Evidence**: `dulwich/filter_branch.py:179-183`, then `dulwich/cli.py:6361` and `dulwich/cli.py:6367`
  ```python
          with tempfile.TemporaryDirectory() as tmpdir:
              # Check out tree to temp directory
              # We need a proper checkout implementation here
              # For now, pass tmpdir to filter and let it handle checkout
              new_tree_sha = self.tree_filter(tree_sha, tmpdir)
                      path = Path(tmpdir) / entry.path.decode()
                          path.write_bytes(obj.data)
  ```
- **Counterevidence checked**: hosts with `receive.fsckObjects` reject such trees. A dulwich clone validates only the HEAD tree on checkout, so the entry must sit in an older commit. Only root-level names are written.
- **Would change the grade**: the attacker has to guess the target path, such as a home directory or a CI runner's path. A delivery channel that runs fsck blocks it.
- **Fix**: before the join at `dulwich/cli.py:6361`, raise `InvalidPathError` when `validate_path(entry.path, validate_path_element_ntfs)` fails. **Test**: a tree entry named `../pwned`, or an absolute path under a test temp dir, makes `filter-branch --tree-filter true` raise, and creates no file outside the filter's temp dir.

## Outside this change

- `dulwich/index.py:2196`: `build_index_from_tree` never checks for a symlink in a leading path component. On a case-insensitive filesystem, one tree holding symlink `A` → `.git` and the file `a/config` gets `.git/config` written during a plain dulwich clone or checkout (`dulwich/worktree.py:841`). The validator confirmed this at high confidence. It predates this change.

## Threat model updates

- `dulwich/filter_branch.py:396`: new surface. `filter_refs` and `CommitFilter` make `porcelain.filter_branch` (`dulwich/porcelain/__init__.py:8183`) and `dulwich filter-branch` (`dulwich/cli.py:6261`) runnable, so history content from any author now reaches disk writes during a rewrite.
- `dulwich/filter_branch.py:212`: contradicts the contract documented at `dulwich/filter_branch.py:88-89`, which says an index filter works on a temporary index. It writes every rewritten tree into the process cwd.

## Coverage

- **Mode**: diff against `main`, merge-base `4a527356b7e9`.
- **Threat model**: dulwich, a pure-Python git library and CLI. The attacker is the author of commits in a history the victim rewrites. The operator and their filter callbacks are trusted. The boundary that mattered is object store to filesystem during the index and tree filters. Owners' file: none. The root `SECURITY.md` is a reporting policy only.
- **Counts**: 1 reviewed (`dulwich/filter_branch.py`), 0 not security-relevant, 0 unfinished.
- **Suppressed**:
  - `dulwich/filter_branch.py:260`, unbounded recursion: a one-shot local command fails with RecursionError before any write, and no shared service is affected. Input tried: a linear chain of 1000 commits.
  - `dulwich/filter_branch.py:436-438`, a KeyError reported as "ref not found" with exit 0: the ref stays unchanged and only the operator's own rewrite is affected. Input tried: a blob missing from one commit.
  - `dulwich/filter_branch.py:241-242` and `:360-361`, a root commit dropped by `commit_filter` returns as a parent on a second visit: the operator's own filter on their own repository, with no gain for a lower-trust party.
  - `dulwich/filter_branch.py:485` and `:512`, an identity `--tag-name-filter cat` leaves tags on the original history: the only harm is to the operator, through their own tag push. This is a correctness gap against git, not a security gain.
  - `dulwich/filter_branch.py:217`, the hard-coded NTFS validator: the same as the default from `get_path_element_validator` (`dulwich/index.py:2128`). It differs only when the user disables protectNTFS. Input tried: `.g\u200cit`.
  - `dulwich/filter_branch.py:346-349`, a copied gpgsig and mergetag: verification runs over the rewritten payload (`dulwich/objects.py:2150`), so the copied signature always reads bad, never good.
- **Process**:
  - One independent auditor ran in fresh context, told nothing of the reviewer's suspicions. One fresh-context validator decided all 9 candidates.
  - Lenses L3 and L10 were investigated in the reviewer's own context; `surfaces.txt` matched no lens. No candidates chained.
  - No deep mode or opt-in passes ran. No repository text addressed reviewers.
