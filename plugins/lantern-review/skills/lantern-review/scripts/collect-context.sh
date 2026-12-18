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
#   surfaces.txt   files grouped by review lens L1-L11, from path and content hints
#   policies.txt   every SECURITY.md in the repository, with the directory it governs
# Diff mode also writes:
#   status.txt     git status
#   commits.txt    commits between the merge-base and HEAD
#   diff.patch     the tracked diff against the merge-base, renames detected
#   untracked.patch  new-file diffs for untracked regular files and symlinks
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
lens_names=(
  "L1 access control and object authorization"
  "L2 injection and interpreters"
  "L3 files, URLs and network"
  "L4 secrets in source"
  "L5 platform-enforced rules and deployment config"
  "L6 CI, build and dependencies"
  "L7 agent and LLM surfaces"
  "L8 cryptography and TLS"
  "L9 concurrency, state and caching"
  "L10 resource exhaustion"
  "L11 data exposure and logging"
)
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
  '(^|/)(parsers?|upload|decompress|unzip|archive|image|resize|pagination)(/|\.|$)'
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
  'while *\(true\)|for *\(;;\)|re\.compile|new RegExp|\.\*\+|maxFileSize|limit\(|max_?length|Content-Length|decompress|inflate|gunzip'
  'console\.(log|error)|logger\.|logging\.|print\(|stack|traceback|DEBUG *= *True|debug: *true|res\.json\(|to_json|toJSON|serialize'
)

: >"$out/surfaces.txt"
total=$(tr -cd '\0' <"$files_list" | wc -c | tr -d ' ')
i=0
while [ $i -lt ${#lens_names[@]} ]; do
  by_path=$(tr '\0' '\n' <"$files_list" | grep -E "${path_re[$i]}" 2>/dev/null)
  by_content=""
  if [ -s "$files_list" ]; then
    by_content=$(xargs -0 sh -c 'for f do [ -f "$f" ] && [ ! -L "$f" ] && [ "$(wc -c <"$f")" -le '"$HINT_MAX_BYTES"' ] && printf "%s\n" "$f"; done' sh <"$files_list" \
      | tr '\n' '\0' | xargs -0 grep -I -l -E -- "${content_re[$i]}" 2>/dev/null)
  fi
  hits=$(printf '%s\n%s\n' "$by_path" "$by_content" | grep -v '^$' | sort -u)
  n=$(printf '%s' "$hits" | grep -c . || true)
  {
    printf '## %s: %s file(s)\n' "${lens_names[$i]}" "$n"
    printf '%s\n' "$hits" | head -60 | sed 's/^/  /'
    [ "$n" -gt 60 ] && printf '  ... and %s more\n' "$((n - 60))"
    echo
  } >>"$out/surfaces.txt"
  i=$((i + 1))
done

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
  echo "CONTEXT DIR: $out"
  echo "  files.tsv surfaces.txt policies.txt$([ "$mode" = diff ] && echo ' status.txt commits.txt diff.patch untracked.patch')"
} | tee "$out/summary.txt"
rm -f "$files_list"
exit 0
