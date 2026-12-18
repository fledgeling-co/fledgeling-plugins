#!/usr/bin/env bash
# git-safe.sh ARGS...: run a read-only git command in a repository under review
# without letting that repository's own configuration run programs.
#
# A repository you are reviewing is untrusted, and so are its .git/config, its
# .gitattributes and its submodules: together they can name an fsmonitor hook,
# an external diff, a textconv or diff command, a clean/smudge filter, a pager,
# a signature verifier, a credential helper, an ssh command or a lazy fetch, and
# git runs those during ordinary status, diff, log, show and blame calls. This
# wrapper turns every one of them off, skips submodules, and then runs git. It
# refuses subcommands that write, and options (including git's abbreviations of
# them) that write files, start a pager or run a program.
#
# It also refuses a repository whose core.worktree moves the work tree to
# another directory, which would turn every read into a read of that directory,
# and it stops git after a deadline, because an include.path that names a FIFO
# blocks git forever.
#
# Allowed subcommands: log, show, diff, blame, grep, status, ls-files, ls-tree,
# rev-parse, merge-base, cat-file. Exit 2 on a refused command.
set -uo pipefail
# GIT_ALLOW_PROTOCOL="" allows no transport at all. It sits above the
# repository's protocol.<name>.allow=always, which the protocol.allow=never
# override below does not.
export GIT_PAGER=cat PAGER=cat GIT_TERMINAL_PROMPT=0 GIT_NO_LAZY_FETCH=1 GIT_ASKPASS=true SSH_ASKPASS=true \
  GIT_ALLOW_PROTOCOL= GIT_OPTIONAL_LOCKS=0

refuse() { echo "git-safe: $1" >&2; exit 2; }

# Deadlines in seconds: the first calls that read the repository's configuration
# stop fast, the command itself gets ten minutes. Perl's alarm is on every macOS
# and nearly every Linux; without perl the calls run with no deadline.
PREPARE_SECONDS=${GIT_SAFE_PREPARE_SECONDS:-30}
RUN_SECONDS=${GIT_SAFE_RUN_SECONDS:-600}
if command -v perl >/dev/null 2>&1; then
  within() { local s=$1; shift; perl -e 'alarm shift @ARGV; exec @ARGV or exit 127' "$s" "$@"; }
else
  within() { shift; "$@"; }
fi

[ $# -ge 1 ] || refuse "usage: git-safe.sh SUBCOMMAND [ARGS...]"
# GIT_DIR and GIT_WORK_TREE would make git read another repository than the one
# the checks below find.
[ -z "${GIT_DIR:-}" ] && [ -z "${GIT_WORK_TREE:-}" ] || refuse "GIT_DIR or GIT_WORK_TREE is set; unset them and run from inside the repository"
sub=$1
case "$sub" in
  log|show|diff|blame|grep|status|ls-files|ls-tree|rev-parse|merge-base|cat-file) ;;
  *) refuse "'$sub' is not an allowed read-only subcommand" ;;
esac

# git accepts any unambiguous prefix of a long option, so match prefixes, not
# whole names: --ou(tput), --op(en-files-in-pager), --ext(-diff), --textc(onv),
# --fil(ters), --show-sig(nature), and the submodule options --ig(nore-submodules),
# --rec(urse-submodules) and --sub(module), which would undo the submodule guard
# below, and --rem(erge-diff) and --diff-m(erges), which can re-run a merge and so
# call a merge driver. Every argument is checked, including those after "--", because for some
# commands "--" can be an option's value (git grep -e --) rather than the end of
# the options; a path that happens to start like one of these is refused too.
for arg in "${@:2}"; do
  case "$arg" in
    --o|--ou*|--op*|--ext*|--textc*|--fil*|--show-sig*|--exec*|--upload*|--paginate|--ig*|--no-ig*|--rec*|--no-rec*|--sub*|--rem*|--diff-m*)
      refuse "option '$arg' is refused because it writes files, starts a pager, runs a program, re-runs a merge or enters a submodule" ;;
    --format=*%G*|--pretty=*%G*|format:*%G*|tformat:*%G*)
      refuse "format '$arg' is refused because %G placeholders run a signature verifier" ;;
  esac
  # git grep -O / -O<pager>, alone or bundled with other short options.
  if [ "$sub" = grep ]; then
    case "$arg" in --*) ;; -*O*) refuse "option '$arg' is refused because -O opens a pager" ;; esac
  fi
done

# Neutralise every filter, diff and merge driver the repository defines, by name. The
# overrides go through GIT_CONFIG_COUNT/KEY/VALUE rather than "-c key=value",
# because a driver name may itself contain "=" and would split a -c argument.
n=0
add() { export "GIT_CONFIG_KEY_$n=$1" "GIT_CONFIG_VALUE_$n=$2"; n=$((n + 1)); }
drivers=$(within "$PREPARE_SECONDS" git config --null --name-only --get-regexp '^(filter|diff|merge)\..+\.(clean|smudge|process|required|command|textconv|driver)$' 2>/dev/null | tr '\0' '\n'; echo "rc=${PIPESTATUS[0]}")
case "${drivers##*rc=}" in
  0|1) ;;  # 1 means no driver is defined
  *) refuse "git could not list the repository configuration within ${PREPARE_SECONDS}s (an include.path may name a FIFO), so its drivers cannot be turned off; review a fresh clone" ;;
esac
while IFS= read -r key; do
  [ -n "$key" ] || continue
  base=${key%.*}
  case "$key" in
    filter.*) add "$base.clean" ""; add "$base.smudge" ""; add "$base.process" ""; add "$base.required" false ;;
    diff.*)   add "$base.command" ""; add "$base.textconv" "" ;;
    merge.*)  add "$base.driver" "" ;;
  esac
done <<< "${drivers%rc=*}"
export GIT_CONFIG_COUNT=$n

# core.worktree can point the work tree at any directory, and every later read
# would then read that directory. The work tree must be the first directory, from
# here upwards, that holds a .git entry. A submodule or a linked worktree sets
# core.worktree to that same directory and passes.
dir=$(pwd -P)
while [ "$dir" != / ] && [ ! -e "$dir/.git" ]; do dir=$(dirname "$dir"); done
top=$(within "$PREPARE_SECONDS" git rev-parse --show-toplevel 2>/dev/null) || top=
if [ -n "$top" ]; then
  [ -e "$dir/.git" ] || refuse "this directory is a git directory with no .git entry whose core.worktree points to $top; review a fresh clone"
  real_top=$(cd "$top" 2>/dev/null && pwd -P) || real_top=$top
  [ "$real_top" = "$dir" ] || refuse "the repository's core.worktree points outside it ($dir has the work tree $top); review a fresh clone"
fi

# Submodules carry their own config and drivers; never descend into them,
# and diff-producing commands never call out to a converter or external diff.
# --no-color because the repository's color.diff=always outranks color.ui=never
# and would put escape codes into output that the agents read.
case "$sub" in
  diff)     set -- diff --ignore-submodules=all --no-ext-diff --no-textconv --no-color "${@:2}" ;;
  log|show) set -- "$sub" --no-ext-diff --no-textconv --no-color "${@:2}" ;;
  status)   set -- status --ignore-submodules=all "${@:2}" ;;
esac

# Attributes come from the empty tree, so the reviewed .gitattributes selects no
# driver at all; the per-name overrides above cover .git/info/attributes.
EMPTY_TREE=4b825dc642cb6eb9a060e54bf8d69288fbee4904
within "$RUN_SECONDS" git --no-pager --attr-source="$EMPTY_TREE" -c core.attributesFile=/dev/null \
  -c core.fsmonitor=false -c core.hooksPath=/dev/null -c core.pager=cat \
  -c diff.external= -c diff.ignoreSubmodules=all -c diff.submodule=short -c status.submoduleSummary=false \
  -c color.diff=never -c color.status=never -c color.grep=never \
  -c submodule.recurse=false -c log.showSignature=false \
  -c log.diffMerges=first-parent -c merge.default=text \
  -c gpg.format=openpgp -c gpg.program=false -c gpg.openpgp.program=false -c gpg.ssh.program=false -c gpg.x509.program=false \
  -c protocol.allow=never -c core.sshCommand=false -c core.gitProxy= \
  -c credential.helper= -c core.askPass=true -c core.alternateRefsCommand= \
  -c color.ui=never -c core.quotepath=off \
  "$@"
