#!/usr/bin/env bash
# Deterministic reclaim for a tier. Defaults to DRY RUN.
#
#   reclaim.sh --tier 15m            what would happen (nothing is touched)
#   reclaim.sh --tier 15m --apply    do it
#
# Only the 15m and 1h bands are implemented here, because only those are
# deterministic enough to run unattended with no model. Everything from 12h up
# needs judgement (is this dev server still wanted, does this worktree hold
# work), so this script MEASURES those and writes a proposal the next
# interactive session reads. It never prompts: a prompt under launchd hangs
# forever holding the agent slot.
set -uo pipefail

TIER="15m"; APPLY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --tier) TIER="${2:-15m}"; shift 2 ;;
    --apply) APPLY=1; shift ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) shift ;;
  esac
done

STATE="$HOME/.claude/mac-doctor"
LEDGER="$STATE/ledger.jsonl"
PROTECTED="$STATE/protected"
SCRIPT_DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
mkdir -p "$STATE/findings" "$STATE/logs"
RUN_ID="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
freed_kb=0; actions=(); kept=()

log() { printf '[%s %s] %s\n' "$RUN_ID" "$TIER" "$1"; }
act() { # act <label> <bytes_kb> <command...>
  local label="$1" kb="$2"; shift 2
  if [ "$APPLY" -eq 1 ]; then
    if "$@" >/dev/null 2>&1; then freed_kb=$((freed_kb+kb)); actions+=("$label"); log "reclaimed $label (~${kb}KB)"
    else log "FAILED $label"; fi
  else
    log "would reclaim $label (~${kb}KB): $*"
  fi
}
protected() { [ -f "$PROTECTED" ] || return 1; grep -qF -- "$1" "$PROTECTED" 2>/dev/null; }
keep() { kept+=("$1"$'\t'"$2"); log "kept $1: $2"; }   # keep <label> <reason>

# Same helper as survey.sh: `timeout` is absent on stock macOS, and a bound
# that silently fails to apply reads as a clean result. Exit 124 means "did not
# finish", which every caller below treats as "keep".
_TB=""
for c in timeout gtimeout; do command -v "$c" >/dev/null 2>&1 && { _TB="$c"; break; }; done
bounded() {
  local s="$1"; shift
  if [ -n "$_TB" ]; then "$_TB" "$s" "$@"; return $?; fi
  # The killer leaves a mark, so a command it stopped returns 124 like
  # timeout(1) does, rather than 143, which callers would read as an ordinary
  # failure -- and for lsof, an ordinary failure means "nothing held open".
  local mark; mark=$(mktemp "${TMPDIR:-/tmp}/mac-doctor-bound.XXXXXX")
  "$@" & local p=$! rc=0
  ( sleep "$s"; kill -TERM "$p" 2>/dev/null && echo fired > "$mark" ) >/dev/null 2>&1 & local w=$!
  wait "$p" 2>/dev/null; rc=$?
  kill "$w" 2>/dev/null
  [ -s "$mark" ] && rc=124
  rm -f "$mark"; return $rc
}

# Anything written to in the last 24 hours, anywhere inside -- not the
# directory's own mtime, which moves only when a top-level entry is added or
# removed, so a build writing deep inside a folder leaves it looking stale.
touched_today() { [ -n "$(find "$1" -mmin -1440 -print -quit 2>/dev/null)" ]; }

# Any file inside held open. `lsof -- <dir>` sees only the directory itself;
# +D walks the tree. A walk that hits its bound returns 124 and counts as held.
held_open() {
  local out rc
  out=$(bounded 20 lsof +D "$1" 2>/dev/null); rc=$?
  [ "$rc" -eq 124 ] && return 0
  [ -n "$out" ]
}

# Only touch repos the user owns. A checkout of someone else's project is not
# ours to clean, however regenerable its build output looks -- and a stray
# `rm -rf` inside a third-party clone is indistinguishable from vandalism when
# they next pull. Owners come from ~/.claude/mac-doctor/owners (one per line),
# defaulting to "no remote at all" plus the ones configured here.
OWNERS_FILE="$STATE/owners"
owned_repo() {
  local repo="$1" url owner
  url=$(git -C "$repo" remote get-url origin 2>/dev/null) || return 0   # no remote: local, ours
  [ -z "$url" ] && return 0
  owner=$(printf '%s' "$url" | sed -E 's#^git@[^:]+:##; s#^https?://[^/]+/##; s#/.*$##')
  [ -f "$OWNERS_FILE" ] || return 1        # remote exists but no allowlist: refuse
  grep -qix -- "$owner" "$OWNERS_FILE"
}

# Walk up from a path to the repo root it belongs to.
repo_root() { git -C "$1" rev-parse --show-toplevel 2>/dev/null; }

free_before=$(df -k /System/Volumes/Data | tail -1 | awk '{print $4}')

# ---- 15m band ---------------------------------------------------------------
# Runaway and orphan processes. Delegated to runaway.sh, which keeps a watchlist
# across runs because a single sample cannot tell a spin loop from a build --
# nothing is signalled until it has been seen runaway on several separate runs
# spanning at least half an hour. Its stderr is progress for this log; its
# stdout is TSV records folded into the ledger below.
RUNAWAY_RECORDS=""
if [ -x "$SCRIPT_DIR/runaway.sh" ]; then
  if [ "$APPLY" -eq 1 ]; then
    RUNAWAY_RECORDS=$("$SCRIPT_DIR/runaway.sh" --apply)
  else
    RUNAWAY_RECORDS=$("$SCRIPT_DIR/runaway.sh")
  fi
  # KILLED records join `actions` so they show up in the existing log line and
  # the existing ledger field; WATCH/KEPT/USER are carried separately, because
  # "seen but not acted on" is the half of the record that makes a recurring
  # leak visible and `actions` has never meant that.
  while IFS=$'\t' read -r kind id units detail; do
    [ -n "$kind" ] || continue
    [ "$kind" = "KILLED" ] && { actions+=("$id ($units)"); log "reclaimed $id ($units processes)"; }
    [ "$kind" = "USER" ] && log "needs user: $id ($units) — $detail"
  done <<< "$RUNAWAY_RECORDS"
fi

# Exited containers only. `exited`/`created` are states a running workload
# cannot be in, which is what makes this safe without judgement.
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  n=$(docker ps -aq --filter status=exited --filter status=created 2>/dev/null | wc -l | tr -d ' ')
  [ "$n" -gt 0 ] && act "docker exited containers ($n)" 0 docker container prune -f
fi

# Automation temp dirs with no live owner. Age-gated so a running test's scratch
# directory is never removed mid-run.
for pat in "/tmp/playwright-"* "/tmp/.org.chromium."* "${TMPDIR:-/tmp}/claude-"*; do
  for p in $pat; do
    [ -e "$p" ] || continue
    protected "$p" && continue
    touched_today "$p" && continue
    held_open "$p" && continue
    # Agents build in temp folders, and a clone or worktree there can hold the
    # only copy of unpushed commits. Whether it does is a judgement this
    # unattended band does not make: any repository inside keeps the folder,
    # and the 7d proposal and a session reclaim check it with git.
    if [ -n "$(find "$p" -maxdepth 6 -name .git -print -quit 2>/dev/null)" ]; then
      keep "temp $p" "holds a git repository; check git status and unpushed commits by hand"
      continue
    fi
    kb=$(du -sxk "$p" 2>/dev/null | awk '{print $1}')
    act "temp $p" "${kb:-0}" rm -rf -- "$p"
  done
done

# ---- 1h band ----------------------------------------------------------------
if [ "$TIER" != "15m" ]; then
  # Build output only, and only where a generator still exists -- "dist" is
  # regenerable because something can rebuild it, not because of its name.
  while IFS= read -r d; do
    repo=$(repo_root "$d") || repo=$(dirname "$d")
    [ -n "$repo" ] || repo=$(dirname "$d")
    protected "$d" && continue
    owned_repo "$repo" || { log "skip (not our repo) $d"; continue; }
    [ -f "$repo/package.json" ] || [ -f "$repo/Makefile" ] || [ -f "$repo/Cargo.toml" ] || continue
    [ -n "$(find "$d" -maxdepth 0 -mtime +7 2>/dev/null)" ] || continue
    touched_today "$d" && continue                        # a build wrote inside it today
    lsof -a -d cwd -- "$repo" >/dev/null 2>&1 && continue   # a process is working here
    kb=$(du -sxk "$d" 2>/dev/null | awk '{print $1}')
    act "build output $d" "${kb:-0}" rm -rf -- "$d"
  done < <(find "${DEV_ROOT:-$HOME/Dev}" -maxdepth 3 \( -name dist -o -name .next -o -name .turbo -o -name .parcel-cache \) -type d -prune 2>/dev/null)
fi

# ---- 12h and beyond: measure and propose, never act -------------------------
if [ "$TIER" = "12h" ] || [ "$TIER" = "1d" ] || [ "$TIER" = "7d" ]; then
  prop="$STATE/findings/proposal-$TIER-$(date -u +%Y%m%dT%H%M%SZ).md"
  {
    echo "# mac-doctor $TIER proposal — $RUN_ID"
    echo
    echo "Generated headless, so nothing here has been applied. Run"
    echo "\`/mac-doctor:mac-doctor $TIER\` in a session to review and act on it."
    echo
    df -h /System/Volumes/Data | tail -1 | awk '{print "Free: "$4" ("$5" used)"}'
    echo
    echo "## Candidates"
    command -v docker >/dev/null 2>&1 && docker system df 2>/dev/null | sed 's/^/    /'
    echo
    # Simulators, sized by simctl. Proposal only: nothing in this script
    # erases, deletes or shuts down a simulator. Guarded because on a Mac with
    # no developer directory the xcrun and python3 shims open an install dialog.
    if [ -d "$(xcode-select -p 2>/dev/null)" ] && xcrun --find simctl >/dev/null 2>&1; then
      bounded 240 python3 -I "$SCRIPT_DIR/simulators.py" --markdown --snapshots 2>/dev/null \
        || echo "## Simulators"$'\n\n'"Not measured: simulators.py did not finish within 240 s."
    fi
  } > "$prop"
  log "wrote proposal $prop"
fi

free_after=$(df -k /System/Volumes/Data | tail -1 | awk '{print $4}')

# Ledger: record kept/skipped as carefully as reclaimed -- a target skipped
# thirty times while always idle is itself a finding, and only the record shows it.
if [ "$APPLY" -eq 1 ]; then
  # Serialising actions must not depend on grep's exit status. This script runs
  # under `set -o pipefail`, and a grep that filters every line exits 1, so the
  # old `|| echo '[]'` fallback fired even though python3 had already printed
  # `[]` -- emitting `[]\n[]` and splitting the record across two lines. It only
  # went wrong on runs that reclaimed nothing, which is most of them, so the
  # corruption hid in the common case and took the ledger with it. Recurrence
  # detection is the whole reason this file exists, and it needs valid JSONL.
  if [ "${#actions[@]}" -gt 0 ]; then
    actions_json=$(printf '%s\n' "${actions[@]}" \
      | python3 -c 'import sys,json; print(json.dumps([l.rstrip("\n") for l in sys.stdin if l.strip()]))')
  else
    actions_json='[]'
  fi
  # Process records carry their own array rather than collapsing into `actions`.
  # A ledger that records only what was done is a log of the tool, not a picture
  # of the machine: an id seen in `observed` across thirty runs and never acted
  # on is the highest-value shape in the file, and `actions` cannot express it.
  # Verdicts use the vocabulary in references/ledger.md.
  processes_json=$(printf '%s' "${RUNAWAY_RECORDS:-}" | python3 -c '
import sys, json
verdict = {"KILLED":"reclaimed","WATCH":"observed","KEPT":"kept","USER":"deferred_to_user"}
out = []
for line in sys.stdin:
    parts = line.rstrip("\n").split("\t")
    if len(parts) < 4 or not parts[0]:
        continue
    kind, ident, units, detail = parts[0], parts[1], parts[2], parts[3]
    try:
        units = int(units)
    except ValueError:
        units = 0
    out.append({"id": ident, "action": verdict.get(kind, "observed"),
                "count": units, "reason": detail})
print(json.dumps(out))')
  [ -n "$processes_json" ] || processes_json='[]'

  # What a gate refused, with the reason. A temp folder kept for holding a
  # repository across many runs is a finding the log line alone cannot show.
  if [ "${#kept[@]}" -gt 0 ]; then
    kept_json=$(printf '%s\n' "${kept[@]}" | python3 -c '
import sys, json
print(json.dumps([dict(zip(("label", "reason"), l.rstrip("\n").split("\t", 1))) for l in sys.stdin if l.strip()]))')
  else
    kept_json='[]'
  fi

  printf '{"run_id":"%s","tier":"%s","mode":"apply","free_kb_before":%s,"free_kb_after":%s,"freed_kb_est":%s,"actions":%s,"kept":%s,"processes":%s}\n' \
    "$RUN_ID" "$TIER" "$free_before" "$free_after" "$freed_kb" "$actions_json" "$kept_json" "$processes_json" \
    >> "$LEDGER"
fi

log "done (mode=$([ "$APPLY" -eq 1 ] && echo apply || echo dry-run), free ${free_before}KB -> ${free_after}KB)"
