#!/usr/bin/env bash
# git-safe.sh ARGS...: run a read-only git command in a repository under review
# without letting that repository's own configuration run programs.
#
# A repository you are reviewing is untrusted, and so is its .git/config and its
# .gitattributes: together they can name an fsmonitor hook, an external diff, a
# textconv or diff command, a clean/smudge filter, a signature verifier or a
# pager, and git runs those during ordinary status, diff, log and blame calls.
# This wrapper turns every one of them off, then runs git. It also refuses
# subcommands that write, and options that write files or run programs.
#
# Allowed subcommands: log, show, diff, blame, grep, status, ls-files,
# rev-parse, merge-base, cat-file. Exit 2 on a refused command.
set -uo pipefail
export GIT_PAGER=cat PAGER=cat GIT_TERMINAL_PROMPT=0

[ $# -ge 1 ] || { echo "usage: git-safe.sh SUBCOMMAND [ARGS...]" >&2; exit 2; }
case "$1" in
  log|show|diff|blame|grep|status|ls-files|rev-parse|merge-base|cat-file) ;;
  *) echo "git-safe: '$1' is not an allowed read-only subcommand" >&2; exit 2 ;;
esac
for arg in "$@"; do
  case "$arg" in
    --output|--output=*|--ext-diff|--textconv|--open-files-in-pager|--open-files-in-pager=*|-O|-O*|--exec-path*|--upload-pack*)
      echo "git-safe: option '$arg' is refused because it writes files or runs programs" >&2; exit 2 ;;
  esac
done

# Neutralise every filter and diff driver the repository defines, by name.
overrides=()
while IFS= read -r key; do
  [ -n "$key" ] || continue
  name=${key#*.}; name=${name%.*}
  case "$key" in
    filter.*) overrides+=(-c "filter.$name.clean=" -c "filter.$name.smudge=" -c "filter.$name.process=" -c "filter.$name.required=false") ;;
    diff.*)   overrides+=(-c "diff.$name.command=" -c "diff.$name.textconv=") ;;
  esac
done < <(command git config --name-only --get-regexp '^(filter|diff)\..+\.(clean|smudge|process|required|command|textconv)$' 2>/dev/null | sort -u)

exec git \
  -c core.fsmonitor=false -c core.hooksPath=/dev/null -c core.pager=cat \
  -c diff.external= -c log.showSignature=false -c gpg.program=false \
  -c color.ui=never -c core.quotepath=off \
  ${overrides[@]+"${overrides[@]}"} "$@"
