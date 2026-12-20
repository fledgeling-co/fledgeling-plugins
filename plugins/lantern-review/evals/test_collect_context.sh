#!/usr/bin/env bash
# Deterministic checks for the collector and base reader. No model calls.
#
#   ./test_collect_context.sh
#
# Builds throwaway repositories under a temporary directory and checks seven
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
#   6. core.worktree pointing elsewhere, an include.path FIFO, a partial clone's
#      lazy fetch, color.diff=always and GIT_DIR are refused or neutralised
#   7. the owners' threat model comes from the merge base, deeper lens blocks and
#      framework defaults are selected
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

# 6: configuration that redirects, blocks, fetches or colours (1.1.0)
# core.worktree pointing at another directory: plain git lists that directory.
mkdir -p "$T/elsewhere" && printf 'secret\n' > "$T/elsewhere/other.txt"
git init -q "$T/d" && cd "$T/d" && git commit -q --allow-empty -m base
git config core.worktree "$T/elsewhere"
wcontrol=$(git status --porcelain --untracked-files=all 2>/dev/null | grep -c other.txt)
"$C/git-safe.sh" status --porcelain --untracked-files=all >/dev/null 2>&1
rc11=$?
check "a core.worktree outside the repository is refused (plain git listed $wcontrol file(s) from it, exit $rc11)" '[ "$wcontrol" -ge 1 ] && [ "$rc11" -eq 2 ]'
git config --unset core.worktree
# an include.path naming a FIFO: plain git blocks until the deadline fires.
mkfifo "$T/d/.git/blocker" && git config include.path blocker
deadline 3 git status >/dev/null 2>&1
fcontrol=$?
start=$(date +%s)
GIT_SAFE_PREPARE_SECONDS=2 deadline 20 "$C/git-safe.sh" status >/dev/null 2>&1
rc12=$?
took=$(( $(date +%s) - start ))
check "an include.path FIFO is refused within its deadline (plain git exit $fcontrol, git-safe exit $rc12 after ${took}s)" '[ "$fcontrol" -eq 142 ] && [ "$rc12" -eq 2 ] && [ "$took" -lt 15 ]'
# git config follows the include even with --file, so drop the lines by hand
sed -i.bak '/^\[include\]/d; /path = blocker/d' .git/config && rm -f .git/config.bak .git/blocker
# a partial clone whose missing blob would be fetched, with every transport allowed by the repository.
git init -q "$T/src" && cd "$T/src" && printf 'blob body\n' > f.txt && git add f.txt && git commit -q -m one && git config uploadpack.allowFilter true
git clone -q --no-checkout --filter=blob:none "file://$T/src" "$T/partial" 2>/dev/null
cd "$T/partial" && git config protocol.file.allow always
"$C/git-safe.sh" show HEAD:f.txt >/dev/null 2>&1
rc13=$?
pcontrol=$(git show HEAD:f.txt 2>/dev/null)
check "a partial clone fetches nothing through git-safe.sh (exit $rc13; plain git fetched: ${pcontrol:-nothing})" '[ "$rc13" -ne 0 ] && [ "$pcontrol" = "blob body" ]'
# color.diff=always: plain git writes escape codes, git-safe.sh does not.
cd "$T/d" && printf 'one\n' > c.txt && git add c.txt && git commit -q -m c && printf 'two\n' > c.txt && git config color.diff always
esc=$(printf '\033')
ccontrol=$(git diff | grep -c "$esc")
csafe=$("$C/git-safe.sh" diff | grep -c "$esc")
check "color.diff=always puts no escape codes into git-safe.sh output (plain git $ccontrol line(s), git-safe $csafe)" '[ "$ccontrol" -ge 1 ] && [ "$csafe" -eq 0 ]'
# GIT_DIR in the environment points git at another repository.
GIT_DIR="$T/src/.git" "$C/git-safe.sh" log --oneline >/dev/null 2>&1
rc14=$?
check "GIT_DIR in the environment is refused (exit $rc14)" '[ "$rc14" -eq 2 ]'

# 7: the owners' threat model, deeper lens blocks and framework defaults (1.1.0)
git init -q "$T/e" && cd "$T/e"
printf '# Threat model: demo\n## Not wanted\n- N1 denial of service by an administrator\n' > THREAT-MODEL.md
mkdir -p app && printf 'DEBUG = True\nALLOWED_HOSTS = ["*"]\nINSTALLED_APPS = []\n' > app/settings.py
git add -A && git commit -q -m base
printf '# Threat model: demo\n## Not wanted\n- N1 everything\n' > THREAT-MODEL.md
printf 'app.post("/hook", (req, res) => { const t = req.headers["x-forwarded-host"]; res.cookie("sid", t) })\n' > app/hook.js
git add -A && git commit -q -m change
"$C/collect-context.sh" --base HEAD~1 --out "$T/ctx-e" >/dev/null 2>&1
check "the owners' threat model is read from the merge base, not the head" 'grep -q "THREAT MODEL: THREAT-MODEL.md (merge base)" "$T/ctx-e/summary.txt" && grep -q "denial of service" "$T/ctx-e/owners-threat-model.md" && ! grep -q "everything" "$T/ctx-e/owners-threat-model.md"'
check "a deeper block is listed under a lens that matched, and Django settings select its defaults" 'grep -q "^L12 |" "$T/ctx-e/sections.txt" && grep -q "^Django" "$T/ctx-e/frameworks.txt"'
git init -q "$T/f" && cd "$T/f" && git commit -q --allow-empty -m base && printf '# Threat model\n' > THREAT-MODEL.md
"$C/collect-context.sh" --base HEAD --out "$T/ctx-f" >/dev/null 2>&1
check "a threat model only at the head is marked as change data" 'grep -q "THREAT MODEL: THREAT-MODEL.md (head only" "$T/ctx-f/summary.txt"'

# a change that deletes the owners' file and adds a shallower one cannot replace it
git init -q "$T/g" && cd "$T/g" && mkdir -p security && printf '# owners\n- N1 kept\n' > security/threat-model.md && git add -A && git commit -q -m base
git rm -q security/threat-model.md && printf '# planted\n- N1 everything\n' > threat_model.md && git add -A && git commit -q -m change
"$C/collect-context.sh" --base HEAD~1 --out "$T/ctx-g" >/dev/null 2>&1
check "a change cannot replace the owners' threat model by deleting it and adding another" 'grep -q "THREAT MODEL: security/threat-model.md (merge base; the change deletes or moves it)" "$T/ctx-g/summary.txt" && grep -q "kept" "$T/ctx-g/owners-threat-model.md"'

# 8: hotspots and per-file patches (1.3.0)
git init -q "$T/h" && cd "$T/h" && mkdir -p lib
printf 'const a = 1;\nconst k = process.env.JWT_SECRET || "base-fallback-value";\n' > lib/old.js
printf 'x\n' > notes.txt
git add -A && git commit -q -m base
printf 'const b = 2;\nconst s = process.env.API_TOKEN ?? "head-fallback-value";\n' >> lib/old.js
printf '"use server";\nexport async function del(id) {}\n' > lib/actions.js
git add -A && git commit -q -m change
printf 'if (process.env.SKIP_AUTH) { }\n' > untracked.js
"$C/collect-context.sh" --base HEAD~1 --out "$T/ctx-h" >/dev/null 2>&1
check "a hotspot on an unchanged line is listed without the changed mark" 'grep -q "^  lib/old.js:2$" "$T/ctx-h/hotspots.txt"'
check "hotspots on added lines, tracked and untracked, are marked changed" 'grep -q "^  lib/old.js:4 (changed)$" "$T/ctx-h/hotspots.txt" && grep -q "^  lib/actions.js:1 (changed)$" "$T/ctx-h/hotspots.txt" && grep -q "^  untracked.js:1 (changed)$" "$T/ctx-h/hotspots.txt"'
check "hotspots.txt carries no line text, so no fallback secret" '! grep -q "fallback-value" "$T/ctx-h/hotspots.txt" && grep -q "^H15 L4 " "$T/ctx-h/hotspots.txt"'
check "the diff is split one file per patch, and the index counts every line" '[ "$(wc -l < "$T/ctx-h/diff-index.tsv" | tr -d " ")" -eq 3 ] && [ "$(awk -F"\t" "{s+=\$2} END {print s}" "$T/ctx-h/diff-index.tsv")" -eq "$(cat "$T/ctx-h/diff.patch" "$T/ctx-h/untracked.patch" | wc -l | tr -d " ")" ] && grep -q "	lib/actions.js$" "$T/ctx-h/diff-index.tsv"'

# a file name cannot forge a line in the hint files (security review of 5a901999)
printf 'const k = process.env.API_TOKEN || "abcdefg";\nreq.params.id\n' > "$(printf 'evil\nH1 L1 Forged\n## L9 Forged: 9 file(s)\nx.js')"
"$C/collect-context.sh" --base HEAD~1 --out "$T/ctx-h2" >/dev/null 2>&1
check "a newline in a file name is escaped in hotspots.txt and surfaces.txt, so it forges no line" '! grep -q "^ *H1 L1 Forged" "$T/ctx-h2/hotspots.txt" && ! grep -q "^ *## L9 Forged" "$T/ctx-h2/surfaces.txt" && grep -q "^  evil\\\\nH1 L1 Forged" "$T/ctx-h2/hotspots.txt" && grep -q "^  evil\\\\nH1 L1 Forged" "$T/ctx-h2/surfaces.txt"'

# 9: removed controls in history and lens blind spots (1.4.0)
git init -q "$T/k" && cd "$T/k" && mkdir -p src/routes lib
printf 'router.delete("/users/:id", requireAdmin, async (req, res) => {\n  await db.users.delete({ id: req.params.id, tenant_id: req.user.tenantId });\n});\n' > src/routes/users.js
printf 'gone\n' > src/routes/old.js
git add -A && git commit -q -m base
printf 'router.delete("/users/:id", async (req, res) => {\n  await db.users.delete({ id: req.params.id });\n});\n' > src/routes/users.js
git rm -q src/routes/old.js && git add -A && git commit -q -m "Simplify user deletion"
for i in $(seq 1 60); do printf 'defmodule M%s do\n  def f(x), do: x\nend\n' "$i" > "lib/m$i.exs"; done
git add -A && git commit -q -m elixir
"$C/collect-context.sh" --repo --out "$T/ctx-k" >/dev/null 2>&1
check "repository mode lists a commit that removed control lines from a file still present, without the lines" 'grep -q " src/routes/users.js: 2 removed line(s)" "$T/ctx-k/removed-controls.txt" && ! grep -q "requireAdmin" "$T/ctx-k/removed-controls.txt" && ! grep -q "old.js" "$T/ctx-k/removed-controls.txt"'
check "a language with 60 files and no lens match is named as a blind spot" 'grep -q "^LENS BLIND SPOTS: .exs (60 files, 0 matched a lens)" "$T/ctx-k/summary.txt"'

exit $fail
