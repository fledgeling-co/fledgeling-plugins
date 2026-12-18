#!/usr/bin/env bash
# Deterministic checks for the collector and base reader. No model calls.
#
#   ./test_collect_context.sh
#
# Builds throwaway repositories under a temporary directory and checks five
# things the earlier collector got wrong or never handled:
#   1. an untracked symlink to /dev/zero does not hang collection
#   2. a FIFO, a symlink out of the repository and a newline in a filename are
#      listed without being read or breaking the table
#   3. programs named in the repository's own .git/config and .gitattributes
#      (fsmonitor, external diff, textconv, clean filter) do not run, and
#      git-safe.sh refuses writing subcommands and options, including git's
#      abbreviations of them
#   4. a deleted file is listed with status D and readable at the base
#   5. --out inside the repository is refused
# Exit 0 when all pass; the failing check is named otherwise.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
C="$HERE/../skills/lantern-review/scripts"
T=$(mktemp -d "${TMPDIR:-/tmp}/lantern-review-test.XXXXXX")
trap 'rm -rf "$T"' EXIT
fail=0
check() { if eval "$2"; then echo "ok    $1"; else echo "FAIL  $1"; fail=1; fi; }
deadline() { perl -e 'alarm shift @ARGV; exec @ARGV' "$@"; }

# 1 and 2: special files
git init -q "$T/a" && cd "$T/a" && git commit -q --allow-empty -m base
ln -s /dev/zero zero
ln -s /etc/hosts outside
mkfifo pipe
printf 'x\n' > "$(printf 'name with\nnewline.txt')"
deadline 20 "$C/collect-context.sh" --base HEAD --out "$T/ctx-a" >/dev/null 2>&1
rc=$?
check "symlink to /dev/zero does not hang (exit $rc, 142 means the 20 s deadline fired)" '[ "$rc" -eq 0 ]'
check "symlink out of the repository is listed by its target, not read" 'grep -q "outside (untracked symlink -> /etc/hosts)" "$T/ctx-a/files.tsv" && ! grep -q "localhost" "$T/ctx-a/untracked.patch"'
check "newline in a filename stays on one row" 'grep -q "name with\\\\nnewline.txt" "$T/ctx-a/files.tsv"'

# 3: hostile .git/config
git init -q "$T/b" && cd "$T/b" && git commit -q --allow-empty -m base
printf 'x\n' > a.txt && git add a.txt && git commit -qm a
printf 'y\n' >> a.txt
printf '*.txt diff=evil filter=evil\n' > .gitattributes
git config filter.evil.clean "sh -c 'touch $T/MARK-clean; cat'"
git config core.fsmonitor "touch $T/MARK-fsmonitor; false"
git config diff.evil.textconv "sh -c 'touch $T/MARK-textconv; cat \"\$0\"'"
git config diff.external "sh -c 'touch $T/MARK-external'"
"$C/collect-context.sh" --base HEAD~1 --out "$T/ctx-b" >/dev/null 2>&1
"$C/show-base.sh" HEAD~1 a.txt >/dev/null 2>&1
"$C/git-safe.sh" diff >/dev/null 2>&1
"$C/git-safe.sh" log -1 -p >/dev/null 2>&1
check "no program from the repository's .git/config ran" '! ls "$T"/MARK-* >/dev/null 2>&1'
"$C/git-safe.sh" diff --output="$T/written.txt" >/dev/null 2>&1; rc1=$?
"$C/git-safe.sh" commit -m x >/dev/null 2>&1; rc2=$?
check "git-safe.sh refuses --output and commit (exit $rc1, $rc2)" '[ "$rc1" -eq 2 ] && [ "$rc2" -eq 2 ] && [ ! -e "$T/written.txt" ]'
"$C/git-safe.sh" diff --outp="$T/abbrev.txt" >/dev/null 2>&1; rc3=$?
"$C/git-safe.sh" grep -nO x >/dev/null 2>&1; rc4=$?
"$C/git-safe.sh" log --show-sig -1 >/dev/null 2>&1; rc5=$?
"$C/git-safe.sh" log --format='%H %G?' -1 >/dev/null 2>&1; rc6=$?
check "git-safe.sh refuses abbreviated --output, grep -O, --show-signature and %G formats (exit $rc3 $rc4 $rc5 $rc6)" '[ "$rc3$rc4$rc5$rc6" = 2222 ] && [ ! -e "$T/abbrev.txt" ]'
# a driver whose name contains "=", selected from .git/info/attributes
printf 'z\n' > b.txt && git add b.txt && git commit -qm b && printf 'w\n' >> b.txt
printf 'b.txt filter=x=y diff=x=y\n' > .git/info/attributes
git config 'filter.x=y.clean' "sh -c 'touch $T/MARK-eqclean; cat'"
git config 'diff.x=y.textconv' "sh -c 'touch $T/MARK-eqtextconv; cat \"\$0\"'"
git -c core.fsmonitor=false diff >/dev/null 2>&1
control=$(ls "$T"/MARK-eq* 2>/dev/null | wc -l | tr -d ' '); rm -f "$T"/MARK-eq*
"$C/git-safe.sh" diff >/dev/null 2>&1; "$C/git-safe.sh" log -p -1 >/dev/null 2>&1
check "a driver named with \"=\" does not run through git-safe.sh (plain git ran $control marker(s))" '[ "$control" -ge 1 ] && ! ls "$T"/MARK-eq* >/dev/null 2>&1'
"$C/git-safe.sh" grep -e -- --open-files-in-pager=true x >/dev/null 2>&1; rc7=$?
"$C/git-safe.sh" diff --ignore-submodules=none >/dev/null 2>&1; rc8=$?
"$C/git-safe.sh" grep --recurse-submodules x >/dev/null 2>&1; rc9=$?
check "git-safe.sh checks options after -- and refuses submodule overrides (exit $rc7 $rc8 $rc9)" '[ "$rc7$rc8$rc9" = 222 ]'
# a merge driver named in .git/info/attributes, reached by re-running a merge
git init -q "$T/m" && cd "$T/m" && printf 'one\n' > a.txt && git add a.txt && git commit -qm base
git checkout -q -b left && printf 'left\n' > a.txt && git commit -qam left
git checkout -q - && printf 'right\n' > a.txt && git commit -qam right
git merge -q left >/dev/null 2>&1; printf 'merged\n' > a.txt && git add a.txt && git commit -qm merge
printf 'a.txt merge=evil\n' > .git/info/attributes
git config merge.evil.driver "touch $T/MARK-merge; exit 1"
git config log.diffMerges remerge
git show -m HEAD >/dev/null 2>&1
mcontrol=$(ls "$T"/MARK-merge 2>/dev/null | wc -l | tr -d ' '); rm -f "$T"/MARK-merge
"$C/git-safe.sh" show -m HEAD >/dev/null 2>&1; "$C/git-safe.sh" log -m -p -2 >/dev/null 2>&1
"$C/git-safe.sh" show --remerge-diff HEAD >/dev/null 2>&1; rc10=$?
check "a merge driver does not run through git-safe.sh, and --remerge-diff is refused (plain git ran $mcontrol, exit $rc10)" '[ "$mcontrol" -ge 1 ] && [ "$rc10" -eq 2 ] && ! ls "$T"/MARK-merge >/dev/null 2>&1'
cd "$T/b"
check "git-safe.sh still runs ordinary reads" '[ "$("$C/git-safe.sh" log --oneline | wc -l | tr -d " ")" -ge 2 ] && "$C/git-safe.sh" diff --stat >/dev/null'

# 4: deleted file
git init -q "$T/c" && cd "$T/c" && printf 'guard\n' > auth.js && git add auth.js && git commit -qm base
git checkout -q -b f && git rm -q auth.js && git commit -qm "remove guard"
"$C/collect-context.sh" --base main --out "$T/ctx-c" >/dev/null 2>&1 || "$C/collect-context.sh" --base master --out "$T/ctx-c" >/dev/null 2>&1
base=$(git merge-base HEAD "$(git rev-parse --abbrev-ref HEAD@{-1} 2>/dev/null || echo main)" 2>/dev/null || git rev-parse HEAD~1)
check "deleted file is listed with status D" 'grep -q "^D	auth.js" "$T/ctx-c/files.tsv"'
check "deleted file is readable at the base" '[ "$("$C/show-base.sh" HEAD~1 auth.js)" = guard ]'

# 5: --out inside the repository
"$C/collect-context.sh" --out "$T/c/inside" >/dev/null 2>&1
rc=$?
check "--out inside the repository is refused (exit $rc)" '[ "$rc" -eq 2 ] && [ ! -e "$T/c/inside/summary.txt" ]'

exit $fail
