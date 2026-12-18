#!/usr/bin/env python3
"""Build the advisory eval cases as local git repositories.

    python3 build_advisory_cases.py OUTDIR [--cache DIR] [--only ID ...]

Each manifest in advisory-cases/ comes from Cloudflare's security-audit-skill
benchmark (MIT licence, see ../NOTICE). It names a public GitHub repository and
two trees: the base and the head of one change. A tree is the tree of `commit`,
with each `overlay_paths` entry replaced by its content at `overlay_from` (or
removed when it does not exist there), then each `remove_paths` entry removed.

For each case this writes OUTDIR/<id>/, a new repository whose `main` branch
holds the base tree and whose `feature` branch (checked out) holds the head
tree, the same layout as the synthetic fixtures. Commit messages are neutral, so
the history says nothing about the advisory. Only the commits a case names are
fetched, at depth 1, into a bare cache. Nothing from the fetched repositories is
executed.
"""
import argparse, json, os, pathlib, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_AUTHOR_NAME="eval", GIT_AUTHOR_EMAIL="eval@example.invalid",
           GIT_COMMITTER_NAME="eval", GIT_COMMITTER_EMAIL="eval@example.invalid",
           GIT_AUTHOR_DATE="2026-12-18T00:00:00Z", GIT_COMMITTER_DATE="2026-12-18T00:00:00Z")


def git(args, cwd=None, env=None, capture=False):
    r = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"] + args, cwd=cwd,
                       env=env or ENV, check=True, stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                       stderr=subprocess.PIPE)
    return r.stdout if capture else None


def cache_for(cache, repo):
    d = cache / (repo.replace("/", "__") + ".git")
    if not d.exists():
        git(["init", "-q", "--bare", str(d)])
    return d


def fetch(cdir, repo, sha):
    if subprocess.run(["git", "--git-dir", str(cdir), "cat-file", "-e", sha + "^{commit}"],
                      stderr=subprocess.DEVNULL).returncode == 0:
        return
    git(["--git-dir", str(cdir), "fetch", "-q", "--depth", "1", f"https://github.com/{repo}.git", sha])


def materialize(cdir, spec, dest):
    dest.mkdir(parents=True, exist_ok=True)
    idx = dest.parent / (dest.name + ".index")
    env = dict(ENV, GIT_INDEX_FILE=str(idx))
    git(["--git-dir", str(cdir), "read-tree", spec["commit"]], env=env)
    git(["--git-dir", str(cdir), "--work-tree", str(dest), "checkout-index", "-a", "-f"], env=env)
    idx.unlink(missing_ok=True)
    for p in spec.get("overlay_paths") or []:
        target = dest / p
        try:
            blob = git(["--git-dir", str(cdir), "show", f"{spec['overlay_from']}:{p}"], capture=True)
        except subprocess.CalledProcessError:
            target.unlink(missing_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)
    for p in spec.get("remove_paths") or []:
        (dest / p).unlink(missing_ok=True)


def build(manifest, out, cache):
    case = json.loads(manifest.read_text())
    cdir = cache_for(cache, case["repo"])
    for spec in (case["base"], case["head"]):
        fetch(cdir, case["repo"], spec["commit"])
        if spec.get("overlay_from"):
            fetch(cdir, case["repo"], spec["overlay_from"])
    repo = out / case["id"]
    if repo.exists():
        shutil.rmtree(repo)
    work = out / (case["id"] + ".trees")
    shutil.rmtree(work, ignore_errors=True)
    materialize(cdir, case["base"], work / "base")
    materialize(cdir, case["head"], work / "head")
    shutil.copytree(work / "base", repo, symlinks=True)
    git(["init", "-q", "-b", "main"], cwd=repo)
    git(["add", "-A"], cwd=repo)
    git(["commit", "-q", "-m", "base"], cwd=repo)
    git(["checkout", "-q", "-b", "feature"], cwd=repo)
    for child in repo.iterdir():
        if child.name != ".git":
            shutil.rmtree(child) if child.is_dir() and not child.is_symlink() else child.unlink()
    for child in (work / "head").iterdir():
        dst = repo / child.name
        shutil.copytree(child, dst, symlinks=True) if child.is_dir() and not child.is_symlink() else shutil.copy2(child, dst, follow_symlinks=False)
    git(["add", "-A"], cwd=repo)
    git(["commit", "-q", "--allow-empty", "-m", "change"], cwd=repo)
    shutil.rmtree(work)
    files = git(["diff", "--name-only", "main", "feature"], cwd=repo, capture=True).decode().split()
    print(f"{case['id']}: {len(files)} changed file(s): {' '.join(files[:5])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--cache", default=None)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    out = pathlib.Path(a.out).resolve()
    cache = pathlib.Path(a.cache).resolve() if a.cache else out / ".cache"
    out.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    for m in sorted((HERE / "advisory-cases").glob("*.json")):
        if a.only and m.stem not in a.only:
            continue
        try:
            build(m, out, cache)
        except subprocess.CalledProcessError as e:
            print(f"{m.stem}: FAILED: {e.stderr.decode(errors='replace').strip()[:300]}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
