#!/usr/bin/env bash
# show-base.sh REF PATH: print PATH as it was at commit REF, read-only.
# lantern-review uses it to read deleted files and the removed side of
# renames at the merge-base. It passes nothing through to git as an option, so
# a path such as "--output=x" is read as a path, not obeyed.
set -uo pipefail
export GIT_PAGER=cat PAGER=cat
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# The reviewed repository's .git/config is untrusted; git-safe.sh turns off what it could run.
git() { "$HERE/git-safe.sh" "$@"; }
if [ $# -ne 2 ]; then echo "usage: show-base.sh REF PATH" >&2; exit 2; fi
ref=$1 path=$2
git rev-parse --verify -q "$ref^{commit}" >/dev/null 2>&1 || { echo "show-base: '$ref' is not a commit" >&2; exit 2; }
type=$(git cat-file -t "$ref:$path" 2>/dev/null) || { echo "show-base: '$path' does not exist at $ref" >&2; exit 2; }
[ "$type" = blob ] || { echo "show-base: '$path' at $ref is a $type, not a file" >&2; exit 2; }
exec git cat-file -p "$ref:$path"
