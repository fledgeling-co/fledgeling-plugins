#!/usr/bin/env bash
# Blind A/B panel over the bundles from build_blind_bundles.py.
#
#   ./run_blind_panel.sh BUNDLE_DIR ROSTER_PY
#
# Judges are the frontier tier of Fledgeling's model roster (models/roster.json,
# read through a skill's scripts/roster.py), one lane per family, plus the daily
# tier's grok lane as a fourth family. Grok was added on 18 December 2026 after
# OpenAI's usage filter refused one bundle and the Google lane returned TIE on all
# nine pairs, which left two families deciding. Each judge sees
# only the bundle text: never the skill, the arm labels or the grading. Each run
# goes from an empty temporary directory so no project instructions load. Raw
# outputs land in BUNDLE_DIR/raw/; the parsed verdicts in BUNDLE_DIR/results.tsv.
# A judge whose output has no VERDICT line is recorded as NONE, never dropped.
set -uo pipefail
DIR=${1:?usage: run_blind_panel.sh BUNDLE_DIR ROSTER_PY}
R=${2:?usage: run_blind_panel.sh BUNDLE_DIR ROSTER_PY}
OUT="$DIR/results.tsv"
mkdir -p "$DIR/raw"
: >"$OUT"
deadline() { perl -e 'alarm shift @ARGV; exec @ARGV' "$@"; }

run_judge() {
  local lane=$1 file=$2 raw=$3 model effort work
  model=$("$R" model "$lane") effort=$("$R" effort "$lane")
  work=$(mktemp -d)
  case "$lane" in
    fable)  (cd "$work" && deadline 900 claude --model "$model" --effort "$effort" --strict-mcp-config -p "$(cat "$file")" </dev/null >"$raw" 2>"$raw.err") ;;
    astra)  (cd "$work" && deadline 900 codex exec --skip-git-repo-check -m "$model" -c model_reasoning_effort="$effort" "$(cat "$file")" </dev/null >"$raw" 2>"$raw.err") ;;
    carbon) (cd "$work" && deadline 900 agy --new-project --model "$model" -p "$(cat "$file")" </dev/null >"$raw" 2>"$raw.err") ;;
    grok)   (cd "$work" && deadline 900 grok -m "$model" --effort "$effort" -p "$(cat "$file")" </dev/null >"$raw" 2>"$raw.err") ;;
  esac
  echo "$? $model $effort" >"$raw.meta"
  rm -rf "$work"
  grep -oiE 'VERDICT:[[:space:]]*\**(A|B|TIE)\b' "$raw" 2>/dev/null | tail -1 | grep -oiE '(A|B|TIE)$' | tr '[:lower:]' '[:upper:]'
}

for f in "$DIR"/pair*.md; do
  [ -e "$f" ] || { echo "no bundles in $DIR" >&2; exit 1; }
  pair=$(basename "$f" .md)
  for lane in ${LANES:-fable astra carbon grok}; do
    (
      v=$(run_judge "$lane" "$f" "$DIR/raw/$pair.$lane.txt")
      printf '%s\t%s\t%s\n' "$pair" "$lane" "${v:-NONE}" >>"$OUT"
    ) &
  done
  wait
done
sort -o "$OUT" "$OUT"
echo "done -> $OUT"
