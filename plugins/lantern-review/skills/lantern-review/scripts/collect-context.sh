#!/usr/bin/env bash
# collect-context.sh: gather what lantern-review reviews, into a scratch
# directory outside the repository, and print a short summary.
#
# Usage:
#   collect-context.sh [--base REF] [--out DIR]            diff mode (default)
#   collect-context.sh --repo [--out DIR] [PATH...]       repository mode
#
# Diff mode resolves a base (the --base ref, else the first of origin/HEAD,
# origin/main, origin/master, main, master that exists, else HEAD), takes the
# merge-base with HEAD, and records every change since it: committed, staged,
# unstaged, deleted, renamed, and untracked files that are not ignored.
#
# Repository mode records every tracked and untracked non-ignored file, limited
# to the PATH arguments when given.
#
# Both modes write, under DIR (default: a new mktemp directory):
#   summary.txt    the lines printed to stdout
#   files.tsv      one row per file in scope: status<TAB>path (diff) or path (repo)
#   surfaces.txt   files grouped by review lens, from path and content hints
#   sections.txt   the deeper lens blocks whose Signals match files in scope
#   frameworks.txt the framework-defaults sections whose configuration files exist
#   removed-controls.txt  repository mode: commits of the last 12 months that removed lines
#                  looking like a control from a file still present (commit, date, path, count)
#   hotspots.txt   path:line of each match for the patterns in references/hotspots.md,
#                  "(changed)" when the change adds or edits the line; never the line itself
#   policies.txt   every SECURITY.md in the repository, with the directory it governs
#   owners-threat-model.md  the repository's own threat model file, when it has one;
#                  in diff mode read from the merge base, so a change cannot edit it away
# Diff mode also writes:
#   status.txt     git status
#   commits.txt    commits between the merge-base and HEAD
#   diff.patch     the tracked diff against the merge-base, renames detected
#   untracked.patch  new-file diffs for untracked regular files and symlinks
#   diffs/NNNN.patch and diff-index.tsv  the same diffs split one file per patch, with
#                  number, line count and path, so a large diff can be read file by file
#
# The script reads only. It never writes inside the repository, runs no project
# code, and makes no network calls. An untracked symlink is shown as its link
# text and never followed, and non-regular files (devices, sockets, FIFOs) are
# listed but not read, because reading /dev/zero through a symlink never ends.
#
# Exit 0 with a summary or a "NO PENDING CHANGES" line; exit 2 when the
# directory is not a git work tree or a named base does not resolve.

set -uo pipefail
export GIT_PAGER=cat PAGER=cat LC_ALL=C
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# The repository under review is untrusted, and so are its .git/config and
# .gitattributes, which can name programs git runs. Every git call goes through
# git-safe.sh, which turns those off.
git_() { "$HERE/git-safe.sh" "$@"; }

UNTRACKED_MAX_BYTES=${LSR_UNTRACKED_MAX_BYTES:-1048576}
HINT_MAX_BYTES=${LSR_HINT_MAX_BYTES:-2097152}
EMPTY_TREE=4b825dc642cb6eb9a060e54bf8d69288fbee4904

mode=diff base_arg="" out="" paths=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) mode=repo ;;
    --base) shift; base_arg=${1:-} ;;
    --base=*) base_arg=${1#--base=} ;;
    --out) shift; out=${1:-} ;;
    --out=*) out=${1#--out=} ;;
    --) shift; while [ $# -gt 0 ]; do paths+=("$1"); shift; done; break ;;
    -*) echo "collect-context: unknown option '$1'" >&2; exit 2 ;;
    *) if [ "$mode" = repo ]; then paths+=("$1"); else base_arg=$1; fi ;;
  esac
  shift
done

if ! git_ rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "collect-context: $(pwd) is not inside a git work tree." >&2
  exit 2
fi
root=$(git_ rev-parse --show-toplevel) || exit 2
cd "$root" || exit 2

if [ -z "$out" ]; then
  out=$(mktemp -d "${TMPDIR:-/tmp}/lantern-review.XXXXXX") || exit 2
else
  mkdir -p "$out" || exit 2
fi
case "$(cd "$out" && pwd -P)/" in
  "$(pwd -P)/"*) echo "collect-context: --out must be outside the repository." >&2; exit 2 ;;
esac

has_commit() { git_ rev-parse --verify -q "$1^{commit}" >/dev/null 2>&1; }

# A path printable on one TSV row: newlines and tabs shown as \n and \t.
esc() { local s=${1//$'\n'/\\n}; s=${s//$'\t'/\\t}; printf '%s' "$s"; }
# esc_nul: NUL-separated paths on stdin, one per line on stdout, with newlines, tabs and other
# control characters escaped, so a file name cannot start a line of its own in a hint file.
esc_nul() { perl -0 -ne 'chomp; s/\n/\\n/g; s/\t/\\t/g; s/([\x00-\x1f\x7f])/sprintf("\\x%02x", ord $1)/ge; print "$_\n"'; }

# Regular, non-symlink file of at most N bytes.
small_regular() { [ -f "$1" ] && [ ! -L "$1" ] && [ "$(wc -c <"$1" | tr -d ' ')" -le "$2" ]; }

files_list="$out/.paths"   # NUL-separated paths in scope, used for hints
: >"$files_list"

if [ "$mode" = diff ]; then
  if [ -n "$base_arg" ]; then
    has_commit "$base_arg" || { echo "collect-context: base ref '$base_arg' does not resolve to a commit." >&2; exit 2; }
    base=$base_arg
  else
    base=""
    for ref in origin/HEAD origin/main origin/master main master; do
      if has_commit "$ref"; then base=$ref; break; fi
    done
    [ -n "$base" ] || base=HEAD
  fi
  if has_commit HEAD; then
    merge_base=$(git_ merge-base "$base" HEAD 2>/dev/null) || merge_base=$(git_ rev-parse "$base^{commit}")
    log_range="$merge_base..HEAD"
  else
    merge_base=$EMPTY_TREE
    log_range=""
  fi

  git_ diff --no-ext-diff --no-textconv --name-status -M -z "$merge_base" -- >"$out/.ns"
  untracked=()
  while IFS= read -r -d '' f; do untracked+=("$f"); done \
    < <(git_ ls-files -z --others --exclude-standard)
  commits=""
  [ -n "$log_range" ] && commits=$(git_ log --no-decorate --format='%h %an %ad %s' --date=short "$log_range")

  if [ ! -s "$out/.ns" ] && [ ${#untracked[@]} -eq 0 ] && [ -z "$commits" ]; then
    echo "NO PENDING CHANGES against $base (merge-base $merge_base) in $root." | tee "$out/summary.txt"
    exit 0
  fi

  # files.tsv from the NUL-separated name-status stream: status, path[, newpath].
  : >"$out/files.tsv"
  read_name_status() {
    local st p1 p2
    while IFS= read -r -d '' st; do
      IFS= read -r -d '' p1 || break
      case "$st" in
        R*|C*) IFS= read -r -d '' p2 || break
               printf '%s\t%s -> %s\n' "$st" "$(esc "$p1")" "$(esc "$p2")" >>"$out/files.tsv"
               printf '%s\0' "$p2" >>"$files_list" ;;
        D)     printf 'D\t%s\n' "$(esc "$p1")" >>"$out/files.tsv" ;;
        *)     printf '%s\t%s\n' "$st" "$(esc "$p1")" >>"$out/files.tsv"
               printf '%s\0' "$p1" >>"$files_list" ;;
      esac
    done <"$out/.ns"
  }
  read_name_status
  : >"$out/untracked.patch"
  skipped=0
  for f in ${untracked[@]+"${untracked[@]}"}; do
    if [ -L "$f" ]; then
      printf '?\t%s (untracked symlink -> %s)\n' "$(esc "$f")" "$(readlink "$f")" >>"$out/files.tsv"
      git_ diff --no-ext-diff --no-textconv --no-index -- /dev/null "$f" >>"$out/untracked.patch"
    elif [ ! -f "$f" ]; then
      printf '?\t%s (untracked, not a regular file: not read)\n' "$(esc "$f")" >>"$out/files.tsv"
      skipped=$((skipped + 1))
    elif small_regular "$f" "$UNTRACKED_MAX_BYTES"; then
      printf '?\t%s (untracked)\n' "$(esc "$f")" >>"$out/files.tsv"
      printf '%s\0' "$f" >>"$files_list"
      git_ diff --no-ext-diff --no-textconv --no-index -- /dev/null "$f" >>"$out/untracked.patch"
    else
      printf '?\t%s (untracked, over %s bytes: read it directly if it is source)\n' "$(esc "$f")" "$UNTRACKED_MAX_BYTES" >>"$out/files.tsv"
      printf '%s\0' "$f" >>"$files_list"
    fi
  done

  git_ status >"$out/status.txt"
  printf '%s\n' "${commits:-(none: uncommitted changes only)}" >"$out/commits.txt"
  git_ diff --no-ext-diff --no-textconv -M "$merge_base" -- >"$out/diff.patch"
else
  base=""; merge_base=""
  : >"$out/files.tsv"
  while IFS= read -r -d '' f; do
    if [ -L "$f" ]; then
      printf '%s (symlink -> %s)\n' "$(esc "$f")" "$(readlink "$f")" >>"$out/files.tsv"
    elif [ -f "$f" ]; then
      printf '%s\n' "$(esc "$f")" >>"$out/files.tsv"
      printf '%s\0' "$f" >>"$files_list"
    fi
  done < <(git_ ls-files -z --cached --others --exclude-standard -- ${paths[@]+"${paths[@]}"} | sort -zu)
  if [ ! -s "$out/files.tsv" ]; then
    echo "NO FILES IN SCOPE in $root${paths[*]:+ for: ${paths[*]}}." | tee "$out/summary.txt"
    exit 0
  fi
fi

# ---- Surface hints: where each lens should look first. Hints, not coverage. ----
# Lens names and the signals of L12 onwards come from references/lenses.md
# ("## Ln Title", then "Lens signals: path=ERE content=ERE"); L1 to L11 keep the
# built-in signals below. Deeper blocks ("#### Title", then "Signals: ERE") are
# matched case-insensitively and listed in sections.txt.
REF="$HERE/../references"
path_re=(
  '(^|/)(routes?|controllers?|handlers?|api|resolvers?|endpoints?|views?|middleware|server|graphql|rpc|admin|auth[a-z]*|permissions?|policies|guards?)(/|\.|$)|(^|/)app/.*/(route|page|actions?)\.[jt]sx?$|(^|/)pages/api/'
  '(^|/)(templates?|views?|queries|sql|db|models?|repositor(y|ies)|serializers?)(/|$)|\.(sql|ejs|hbs|jinja2?|j2|erb|twig|mustache|vue|svelte)$'
  '(^|/)(uploads?|files?|storage|download|proxy|fetch|webhooks?|redirects?|import)(/|\.|$)'
  '(^|/)\.env(\.|$)|\.(pem|key|p12|pfx|jks|keystore|ppk)$|(^|/)(credentials?|secrets?)(/|\.|$)|(^|/)\.npmrc$|(^|/)\.pypirc$|(^|/)id_(rsa|ed25519|ecdsa)'
  '(^|/)(firestore|storage|database)\.rules(\.json)?$|\.rules$|(^|/)supabase/|(^|/)(terraform|infra|k8s|kubernetes|helm|charts|deploy|deployment)/|\.tf$|(^|/)(nginx|envoy|httpd|caddy)[^/]*\.conf$|(^|/)Caddyfile$|(^|/)(vercel|netlify|firebase|app|serverless|wrangler)\.(json|toml|ya?ml)$|(^|/)next\.config\.|(^|/)(iam|rbac|policy|policies)[^/]*\.(json|ya?ml)$|(^|/)\.htaccess$'
  '(^|/)\.github/(workflows|actions)/|(^|/)\.gitlab-ci\.ya?ml$|(^|/)(Jenkinsfile|azure-pipelines\.ya?ml|bitbucket-pipelines\.yml)$|(^|/)\.circleci/|(^|/)Dockerfile[^/]*$|(^|/)docker-compose[^/]*$|(^|/)(package\.json|package-lock\.json|pnpm-lock\.yaml|yarn\.lock|bun\.lockb?|requirements[^/]*\.txt|poetry\.lock|uv\.lock|Pipfile(\.lock)?|pyproject\.toml|setup\.(py|cfg)|go\.(mod|sum)|Cargo\.(toml|lock)|Gemfile(\.lock)?|composer\.(json|lock)|pom\.xml|build\.gradle(\.kts)?|Package\.(swift|resolved)|Podfile(\.lock)?)$|(^|/)(install|setup|bootstrap|release|deploy)[^/]*\.sh$|(^|/)Makefile$'
  '(^|/)(SKILL|CLAUDE|AGENTS|GEMINI)\.md$|(^|/)\.(claude|codex|cursor|agents|gemini|windsurf)/|(^|/)\.mcp\.json$|(^|/)mcp[^/]*\.json$|\.mdc$|(^|/)hooks?/|(^|/)prompts?/|(^|/)\.github/copilot-instructions\.md$'
  '(^|/)(crypto|tls|ssl|certs?|keys?|jwt|jwks|tokens?|signing|cipher|kms)(/|\.|$)'
  '(^|/)(cache|queue|jobs?|workers?|locks?|session|payments?|billing|wallet|ledger|quota)(/|\.|$)'
  '(^|/)(parsers?|upload|decompress|unzip|archive|image|resize|pagination|sanitiz[a-z]*|scrub[a-z]*|transports?)(/|\.|_|$)'
  '(^|/)(log(ger|ging)?|telemetry|analytics|errors?|debug|serializ(e|er|ers))(/|\.|$)'
)
content_re=(
  'req\.(params|query|body)|request\.(args|form|json)|@(Get|Post|Put|Patch|Delete)Mapping|@app\.(get|post|put|patch|delete|route)|router\.(get|post|put|patch|delete)|getServerSession|currentUser|isAdmin|hasRole|authorize|ownerId|tenant_?id|userId'
  'child_process|exec(Sync)?\(|spawn\(|subprocess|os\.system|Runtime\.getRuntime|eval\(|new Function|dangerouslySetInnerHTML|innerHTML|v-html|\|safe|mark_safe|raw\(|\$queryRaw|executeRaw|text\(f?["'\'']|cursor\.execute|pickle\.loads?|yaml\.load\(|unserialize\(|ObjectInputStream|XMLParser|DocumentBuilder|lxml|Marshal\.load|render_template_string|merge\(|deepmerge|Object\.assign\('
  'path\.join|os\.path\.join|send_?[Ff]ile|createReadStream|readFile|open\(|unzip|extractall|tarfile|zipfile|fetch\(|axios|requests\.(get|post)|urllib|http\.Get|redirect\(|Location:|callbackUrl|returnTo|next='
  'AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[abprs]-|ghp_[A-Za-z0-9]{20,}|sk_live_|sk-[A-Za-z0-9]{20,}|api[_-]?key|secret[_-]?key|password\s*[:=]|token\s*[:=]|postgres(ql)?://[^ ]*:[^ ]*@|mongodb(\+srv)?://[^ ]*:[^ ]*@'
  'allow (read|write)|request\.auth|auth\.uid\(\)|CREATE POLICY|ENABLE ROW LEVEL SECURITY|security definer|"Principal"|"Effect"|Access-Control-Allow|cors\(|credentials: *true|SameSite|HttpOnly|Content-Security-Policy|publicRead|public-read|AllUsers|allUsers'
  'pull_request_target|workflow_run|\$\{\{ *github\.event|permissions:|secrets\.|curl [^|]*\| *(ba)?sh|wget [^|]*\| *(ba)?sh|postinstall|preinstall|"(pre|post)?install"|git\+https?://|github:'
  'anthropic|openai|ChatCompletion|messages\.create|generateText|streamText|tool_use|tools *[:=]|system_prompt|systemPrompt|allowed-tools|\!`|dangerously|--yolo|bypassPermissions'
  'createCipher|createHash|crypto\.|InsecureSkipVerify|rejectUnauthorized|verify *= *False|CERT_NONE|ssl\._create_unverified|MD5|SHA1|sha1|DES|ECB|Math\.random|random\.random|jwt\.(decode|verify)|alg|algorithms|bcrypt|scrypt|pbkdf2|argon2|timingSafeEqual|compare_digest|hmac'
  'Promise\.all|async |await |mutex|lock\(|transaction|SELECT .* FOR UPDATE|setTimeout|cache\.(get|set)|memoize|singleflight|idempotency|nonce|replay'
  'while *\(true\)|for *\(;;\)|re\.compile|new RegExp|Regexp\.new|=~|\.match\?|re\.(search|match|fullmatch|sub)\(|\.\*\+|maxFileSize|limit\(|max_?length|Content-Length|decompress|inflate|gunzip|body\.read|\.read\(\)|ReadAll\(|readAll|[Qq]ueue\.pop|\.pop\(timeout|\.synchronize|ConditionVariable|\.wait\(|recv\('
  'console\.(log|error)|logger\.|logging\.|print\(|stack|traceback|DEBUG *= *True|debug: *true|res\.json\(|to_json|toJSON|serialize'
)


readable="$out/.readable"   # NUL-separated regular, non-symlink files small enough to grep
if [ -s "$files_list" ]; then
  xargs -0 sh -c 'for f do [ -f "$f" ] && [ ! -L "$f" ] && [ "$(wc -c <"$f")" -le '"$HINT_MAX_BYTES"' ] && printf "%s\0" "$f"; done' sh <"$files_list" >"$readable"
else
  : >"$readable"
fi
# match_files PATH_ERE CONTENT_ERE [-i]: files in scope whose path or content matches.
match_files() {
  local pe=$1 ce=$2 flag=${3:-} bp="" bc=""
  [ -n "$pe" ] && bp=$(esc_nul <"$files_list" | grep -E $flag -- "$pe" 2>/dev/null)
  [ -n "$ce" ] && [ -s "$readable" ] && bc=$(xargs -0 grep -I -l --null -E $flag -- "$ce" <"$readable" 2>/dev/null | esc_nul)
  printf '%s\n%s\n' "$bp" "$bc" | grep -v '^$' | sort -u
}
list_hits() {  # list_hits HITS LIMIT: indented, capped
  local hits=$1 lim=$2 n
  n=$(printf '%s' "$hits" | grep -c . || true)
  printf '%s\n' "$hits" | grep -v '^$' | head -"$lim" | sed 's/^/  /'
  [ "$n" -gt "$lim" ] && printf '  ... and %s more\n' "$((n - lim))"
  return 0
}

: >"$out/surfaces.txt"
total=$(tr -cd '\0' <"$files_list" | wc -c | tr -d ' ')
lenses_seen=0
lenses_hit=" "   # lenses with at least one file; a deeper block is listed only under one of them
while IFS=$'\t' read -r lnum ltitle lpath lcontent; do
  idx=$(( ${lnum#L} - 1 ))
  if [ -z "$lpath$lcontent" ] && [ "$idx" -lt ${#path_re[@]} ]; then
    lpath=${path_re[$idx]}; lcontent=${content_re[$idx]}
  fi
  hits=$(match_files "$lpath" "$lcontent")
  n=$(printf '%s' "$hits" | grep -c . || true)
  [ "$n" -gt 0 ] && printf '%s\n' "$hits" >>"$out/.lenshits"
  { printf '## %s %s: %s file(s)\n' "$lnum" "$ltitle" "$n"; [ "$n" -gt 0 ] && list_hits "$hits" 60; echo; } >>"$out/surfaces.txt"
  [ "$n" -gt 0 ] && lenses_hit="$lenses_hit$lnum "
  lenses_seen=$((lenses_seen + 1))
done < <(awk '
  function flush() { if (num != "") printf "%s\t%s\t%s\t%s\n", num, title, lp, lc }
  /^## L[0-9]+ / { flush(); num = $2; title = substr($0, length($2) + 5); lp = ""; lc = ""; next }
  /^Lens signals: / && num != "" {
    line = substr($0, 15); i = index(line, " content=")
    if (i > 0) { lp = substr(line, 1, i - 1); lc = substr(line, i + 9) } else { lp = line }
    sub(/^path=/, "", lp)
  }
  END { flush() }' "$REF/lenses.md")
[ "$lenses_seen" -gt 0 ] || echo "(references/lenses.md has no lens headings)" >>"$out/surfaces.txt"

# ---- Lens blind spots: a language with many files in scope that almost no lens signal matched. ----
# Thresholds follow deepsec's coverage policy: at least 50 files, at least a fifth of the files in
# scope, and under 1% of them matched by any lens. Those files still need routing by reading.
blind_spots=$(esc_nul <"$files_list" | awk -v hitsfile="$out/.lenshits" '
  function ext(p,   b) { b = p; sub(/.*\//, "", b); if (b !~ /\./ || b ~ /^\.[^.]*$/) return "(none)"; sub(/.*\./, "", b); return "." tolower(b) }
  BEGIN { while ((getline l < hitsfile) > 0) hit[l] = 1 }
  { e = ext($0); tot[e]++; all++; if ($0 in hit) h[e]++ }
  END { for (e in tot) if (e != "(none)" && tot[e] >= 50 && tot[e] >= 0.2 * all && (h[e] + 0) < 0.01 * tot[e])
          printf "%s (%d files, %d matched a lens)\n", e, tot[e], h[e] + 0 }' 2>/dev/null | sort)
rm -f "$out/.lenshits"

# ---- Deeper lens blocks whose signals match, under lenses that have files. ----
# Block signals are single words that also occur outside the risk ("extern", "export"), so a
# block counts only when its lens matched a file too.
: >"$out/sections.txt"
sections_hit=0
while IFS=$'\t' read -r lnum btitle bre; do
  [ -n "$bre" ] || continue
  case "$lenses_hit" in *" $lnum "*) ;; *) continue ;; esac
  hits=$(match_files "$bre" "$bre" -i)
  [ -n "$hits" ] || continue
  sections_hit=$((sections_hit + 1))
  { printf '%s | %s\n' "$lnum" "$btitle"; list_hits "$hits" 8; } >>"$out/sections.txt"
done < <(awk '
  /^## L[0-9]+ / { num = $2; next }
  /^#### / { title = substr($0, 6); want = 1; next }
  want && /^Signals: / { printf "%s\t%s\t%s\n", num, title, substr($0, 10); want = 0; next }
  { want = 0 }' "$REF/lenses.md")
[ "$sections_hit" -gt 0 ] || echo "(no deeper lens block matched the files in scope)" >"$out/sections.txt"

# ---- Framework and server defaults: configuration files anywhere in the repository. ----
: >"$out/frameworks.txt"
frameworks_hit=0
if [ -f "$REF/framework-defaults.md" ]; then
  # Configuration under test, fixture and example directories is not the application's.
  allpaths=$(git_ ls-files --cached --others --exclude-standard 2>/dev/null \
    | grep -vE '(^|/)(test|tests|__tests__|spec|specs|fixtures?|examples?|docs?)/|\.(test|spec)\.[a-z]+$')
  while IFS=$'\t' read -r fname fre cre; do
    [ -n "$fre" ] || continue
    hits=$(printf '%s\n' "$allpaths" | grep -E -- "$fre" 2>/dev/null)
    if [ -n "$hits" ] && [ -n "$cre" ]; then
      hits=$(printf '%s\n' "$hits" | while IFS= read -r f; do
        small_regular "$f" "$HINT_MAX_BYTES" && grep -I -q -E -- "$cre" "$f" 2>/dev/null && printf '%s\n' "$f"; done)
    fi
    [ -n "$hits" ] || continue
    frameworks_hit=$((frameworks_hit + 1))
    { printf '%s\n' "$fname"; list_hits "$hits" 8; } >>"$out/frameworks.txt"
  done < <(awk '
    function flush() { if (name != "") printf "%s\t%s\t%s\n", name, files, content }
    /^## / { flush(); name = substr($0, 4); files = ""; content = ""; next }
    /^Files: / { files = substr($0, 8); next }
    /^Content: / { content = substr($0, 10); next }
    END { flush() }' "$REF/framework-defaults.md")
fi
[ "$frameworks_hit" -gt 0 ] || echo "(no framework or server configuration from references/framework-defaults.md found)" >"$out/frameworks.txt"

# ---- Per-file patches, so that no read limit cuts a large diff short. ----
# diffs/NNNN.patch holds one file's diff; diff-index.tsv lists number, line count and path.
if [ "$mode" = diff ]; then
  mkdir -p "$out/diffs"
  cat "$out/diff.patch" "$out/untracked.patch" | awk -v dir="$out/diffs" '
    function finish() { if (f != "") { close(f); printf "%04d\t%d\t%s\n", n, lines, path >> (dir "/../diff-index.tsv") } }
    /^diff --git / {
      finish(); n++; f = sprintf("%s/%04d.patch", dir, n); lines = 0
      path = $0; sub(/^diff --git a\//, "", path); i = index(path, " b/"); if (i > 0) path = substr(path, i + 3)
    }
    f != "" { print > f; lines++ }
    END { finish() }'
  [ -f "$out/diff-index.tsv" ] || : >"$out/diff-index.tsv"
fi

# ---- Hotspots: lines matching the precise patterns of references/hotspots.md. ----
# Only path:line is written, never the line, because a hit can sit on a credential. In diff
# mode a hit on a line the change adds or edits is marked "(changed)".
: >"$out/hotspots.txt"
hotspots_hit=0
changed="$out/.changed"   # path<TAB>line for each added or edited line
: >"$changed"
if [ "$mode" = diff ]; then
  cat "$out/diff.patch" "$out/untracked.patch" | awk '
    /^\+\+\+ / { p = $0; sub(/^\+\+\+ (b\/)?/, "", p); next }
    /^--- / { next }
    /^@@ / { s = $0; sub(/^@@ -[0-9,]+ \+/, "", s); sub(/[, ].*/, "", s); ln = s + 0; next }
    /^\+/ { if (p != "" && p != "/dev/null") printf "%s\t%d\n", p, ln; ln++; next }
    /^ / { ln++ }' >"$changed"
fi
if [ -f "$REF/hotspots.md" ] && [ -s "$readable" ]; then
  # Fields are split on \037 rather than tab: read collapses adjacent tabs, which would drop
  # an empty Case field and shift the pattern into its place.
  while IFS=$'\037' read -r hid hlens htitle hcase hre; do
    [ -n "$hre" ] || continue
    flag=""; [ "$hcase" = any ] && flag="-i"
    # grep --null writes "name\0line:text\n"; a name may hold newlines, the text cannot, so
    # parse records by their NUL and escape the name before it reaches a line of output.
    hits=$(xargs -0 grep -I -n -H --null -E $flag -- "$hre" <"$readable" 2>/dev/null \
      | perl -0777 -ne 'while (/([^\0]*)\0([0-9]+):[^\n]*\n/g) { my ($f, $l) = ($1, $2);
          $f =~ s/\n/\\n/g; $f =~ s/\t/\\t/g; $f =~ s/([\x00-\x1f\x7f])/sprintf("\\x%02x", ord $1)/ge;
          print "$f\t$l\n" }' \
      | awk -F'\t' -v ch="$changed" '
          BEGIN { while ((getline l < ch) > 0) c[l] = 1 }
          { k = $1 "\t" $2; printf "%s:%s%s\n", $1, $2, (k in c) ? " (changed)" : "" }')
    [ -n "$hits" ] || continue
    hotspots_hit=$((hotspots_hit + 1))
    { printf '%s %s %s\n' "$hid" "$hlens" "$htitle"; list_hits "$(printf '%s\n' "$hits" | sort -t: -k1,1 -k2,2n)" 12; } >>"$out/hotspots.txt"
  done < <(awk '
    function flush() { if (id != "") printf "%s\037%s\037%s\037%s\037%s\n", id, lens, title, cs, pat }
    /^### H[0-9]+ L[0-9]+ / { flush(); id = $2; lens = $3; title = substr($0, length($2) + length($3) + 7); pat = ""; cs = ""; next }
    /^Pattern: / && id != "" { pat = substr($0, 10); next }
    /^Case: / && id != "" { cs = substr($0, 7); next }
    END { flush() }' "$REF/hotspots.md")
fi
rm -f "$changed"
[ "$hotspots_hit" -gt 0 ] || echo "(no line matched a pattern in references/hotspots.md)" >"$out/hotspots.txt"

# ---- Removed controls in history (repository mode). ----
# Commits from the last 12 months (at most 300) whose removed lines look like a control: an auth
# or permission check, a guard, CSRF, a signature or token check, a rate limit, a sanitiser or an
# owner or tenant condition. Only commit, date, path and a count are written, never the lines.
: >"$out/removed-controls.txt"
removed_hit=0
if [ "$mode" = repo ] && has_commit HEAD; then
  CONTROL_RE='(assert|ensure|check|verify|require|enforce|guard|can)[a-z_]*(auth|user|admin|role|permission|login|session|owner|member|scope|org|tenant|access|account|team|signature|token|csrf|webhook)|login_required|permission_required|useguards|authoriz|is_?admin|has_?(role|permission|access|scope)|check_?(auth|permission|access|owner|scope)|verify[a-z_]*(signature|token|jwt|hmac|csrf|webhook)|csrf|xsrf|before_action|before_request|permission_classes|current_user|ratelimit|rate_limit|throttle|sanitiz|escape[(]|dompurify|ensure_?owner|owner_?id|tenant_?id|org_?id|account_?id|timingsafeequal|compare_digest'
  git_ log --since=12.months --max-count=300 --date=short --format='@@COMMIT %h %ad' -p -U0 \
      --no-ext-diff --no-textconv -- ${paths[@]+"${paths[@]}"} 2>/dev/null \
    | awk -v re="$CONTROL_RE" '
        /^@@COMMIT / { c = $3 "\t" $2; next }
        /^diff --git / { f = ""; next }
        /^--- / { next }
        /^\+\+\+ / { f = substr($0, 5); sub(/^b\//, "", f); next }
        /^-/ { if (f != "" && f != "/dev/null" && tolower(substr($0, 2)) ~ re) n[c "\t" f]++; next }
        END { for (k in n) print k "\t" n[k] }' \
    | sort -r | while IFS=$'\t' read -r d h f k; do
        [ -f "$f" ] && printf '%s %s %s: %s removed line(s) that look like a control\n' "$h" "$d" "$(esc "$f")" "$k"
      done >"$out/.removed"
  removed_hit=$(grep -c . "$out/.removed" || true)
  head -40 "$out/.removed" >"$out/removed-controls.txt"
  [ "$removed_hit" -gt 40 ] && printf '... and %s more\n' "$((removed_hit - 40))" >>"$out/removed-controls.txt"
  rm -f "$out/.removed"
fi
[ "$removed_hit" -gt 0 ] || echo "(no commit in the last 12 months removed a line that looks like a control from a file still present, or diff mode)" >"$out/removed-controls.txt"

# ---- The owners' threat model file. ----
TM_MAX_BYTES=60000
tm_path="" tm_from="none"
tm_standard=(THREAT-MODEL.md docs/threat-model.md docs/security/threat-model.md .security/threat-model.md)
# shallowest_tm: from a NUL-separated path list on stdin, the shallowest threat model file
# outside vendored and test directories, then the first in alphabetical order.
shallowest_tm() {
  tr '\0' '\n' | grep -iE '(^|/)threat[-_ ]?model\.(md|markdown|txt)$' \
    | grep -vE '(^|/)(node_modules|vendor|third_party|test|tests|__tests__|fixtures)/' \
    | awk -F/ '{ print NF "\t" $0 }' | sort -n -k1,1 -k2 | cut -f2- | head -1
}
# In diff mode the base decides: the candidates, including the fallback name search, come
# from the merge-base tree, so a change cannot add, move or delete a file to replace it.
if [ "$mode" = diff ] && [ "$merge_base" != "$EMPTY_TREE" ]; then
  base_fallback=$(git_ ls-tree -r -z --name-only "$merge_base" 2>/dev/null | shallowest_tm)
  for c in "${tm_standard[@]}" ${base_fallback:+"$base_fallback"}; do
    if git_ cat-file -e "$merge_base:$c" 2>/dev/null; then
      git_ cat-file -p "$merge_base:$c" 2>/dev/null | head -c "$TM_MAX_BYTES" >"$out/owners-threat-model.md"
      tm_path=$c tm_from="merge base"
      [ -f "$c" ] || tm_from="merge base; the change deletes or moves it"
      break
    fi
  done
fi
if [ -z "$tm_path" ]; then
  head_fallback=$(git_ ls-files -z --cached 2>/dev/null | shallowest_tm)
  for c in "${tm_standard[@]}" ${head_fallback:+"$head_fallback"}; do
    if small_regular "$c" 10000000; then
      head -c "$TM_MAX_BYTES" "$c" >"$out/owners-threat-model.md"
      tm_path=$c
      if [ "$mode" = diff ]; then tm_from="head only: change data, drops nothing"; else tm_from="working tree"; fi
      break
    fi
  done
fi

# ---- Policies: every SECURITY.md, with the directory it governs. ----
: >"$out/policies.txt"
while IFS= read -r -d '' p; do
  d=$(dirname "$p")
  printf '== %s (applies to %s and below) ==\n' "$p" "$d" >>"$out/policies.txt"
  if small_regular "$p" 20000; then cat "$p" >>"$out/policies.txt"; else echo "(over 20000 bytes or not a regular file: read it directly)" >>"$out/policies.txt"; fi
  echo >>"$out/policies.txt"
done < <(git_ ls-files -z --cached --others --exclude-standard -- 'SECURITY.md' '*/SECURITY.md')
[ -s "$out/policies.txt" ] || echo "(no SECURITY.md in this repository)" >"$out/policies.txt"

rm -f "$out/.ns"
in_scope=$(grep -c . "$out/files.tsv")
{
  echo "REPOSITORY: $root"
  echo "MODE: $mode"
  if [ "$mode" = diff ]; then
    echo "BASE: $base (merge-base $merge_base)"
    echo "FILES IN SCOPE: $in_scope ($(grep -c $'^D\t' "$out/files.tsv") deleted, $(grep -c $'^?\t' "$out/files.tsv") untracked, ${skipped:-0} not regular files)"
    echo "DIFF LINES: $(wc -l <"$out/diff.patch" | tr -d ' ') tracked, $(wc -l <"$out/untracked.patch" | tr -d ' ') untracked"
  else
    echo "PATHS: ${paths[*]:-(whole repository)}"
    echo "FILES IN SCOPE: $in_scope ($total readable regular files)"
  fi
  echo "POLICIES: $(grep -c '^== ' "$out/policies.txt" || true) SECURITY.md file(s)"
  echo "THREAT MODEL: ${tm_path:-none} (${tm_from})"
  echo "LENS BLOCKS MATCHED: $sections_hit; FRAMEWORKS FOUND: $frameworks_hit; HOTSPOT PATTERNS HIT: $hotspots_hit"
  echo "LENS BLIND SPOTS: ${blind_spots:-none}" | tr '\n' ';' | sed 's/;$//'; echo
  [ "$mode" = repo ] && echo "REMOVED CONTROLS IN HISTORY: $removed_hit commit-file pair(s) in the last 12 months"
  echo "CONTEXT DIR: $out"
  echo "  summary.txt files.tsv surfaces.txt sections.txt frameworks.txt hotspots.txt policies.txt$([ "$mode" = repo ] && echo ' removed-controls.txt')$([ -n "$tm_path" ] && echo ' owners-threat-model.md')$([ "$mode" = diff ] && echo ' status.txt commits.txt diff.patch untracked.patch diff-index.tsv diffs/')"
} | tee "$out/summary.txt"
rm -f "$files_list" "$readable"
exit 0
