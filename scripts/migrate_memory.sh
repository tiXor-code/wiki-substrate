#!/usr/bin/env bash
# One-time migration: move ~/.claude/mind (except john/) and per-project memory
# dirs into ~/wiki/memory, upgrade files to full wiki format, and replace the
# originals with symlinks pointing into the vault.
#
# Idempotent: re-running skips items already migrated. Safe to run multiple times.
# Dry-run: DRY=1 bash migrate_memory.sh  (prints what it would do, makes no changes)

set -euo pipefail

HOME_DIR="${HOME}"
MIND="${HOME_DIR}/.claude/mind"
PROJECTS="${HOME_DIR}/.claude/projects"
VAULT_MIND="${HOME_DIR}/wiki/memory/mind"
VAULT_CARDS="${HOME_DIR}/wiki/memory/cards"
SCRIPTS="${HOME_DIR}/wiki/scripts"
LOG_FILE="${HOME_DIR}/wiki/log.md"
TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
TODAY="$(date -u +%Y-%m-%d)"
DRY="${DRY:-0}"

run() {
  if [ "$DRY" = "1" ]; then
    echo "DRY: $*"
  else
    eval "$@"
  fi
}

announce() { printf '\n== %s ==\n' "$*"; }

announce "migrate_memory.sh starting (DRY=${DRY})"
mkdir -p "$VAULT_MIND" "$VAULT_CARDS"

#---------------------------------------------------------------- mind/ move
announce "migrating ~/.claude/mind → ~/wiki/memory/mind (excluding john/)"

if [ ! -d "$MIND" ]; then
  echo "no ~/.claude/mind — skipping"
else
  # Iterate each top-level entry; skip john/ and already-symlinked items.
  while IFS= read -r -d '' entry; do
    base="$(basename "$entry")"
    [ "$base" = "." ] && continue
    [ "$base" = ".." ] && continue
    [ "$base" = "john" ] && { echo "skip: mind/john (guardrail)"; continue; }

    src="$MIND/$base"
    dst="$VAULT_MIND/$base"

    if [ -L "$src" ]; then
      echo "skip: $src is already a symlink"
      continue
    fi

    if [ -e "$dst" ]; then
      echo "skip: $dst already exists in vault"
      # still ensure source is a symlink
      if [ -e "$src" ] && [ ! -L "$src" ]; then
        echo "  source $src exists as real file but vault copy already present; leaving source untouched"
      fi
      continue
    fi

    echo "move:    $src → $dst"
    run "mv \"$src\" \"$dst\""
    echo "symlink: $src → $dst"
    run "ln -s \"$dst\" \"$src\""
  done < <(find "$MIND" -mindepth 1 -maxdepth 1 -print0)
fi

#---------------------------------------------------------------- project memory dirs
announce "migrating per-project auto-memory dirs"

if [ ! -d "$PROJECTS" ]; then
  echo "no ~/.claude/projects — skipping"
else
  for proj_dir in "$PROJECTS"/*/; do
    [ -d "$proj_dir" ] || continue
    mem="$proj_dir/memory"
    [ -e "$mem" ] || continue

    if [ -L "$mem" ]; then
      echo "skip: $mem already a symlink"
      continue
    fi

    proj_id="$(basename "$proj_dir")"
    # Derive a short slug: take trailing segment after last '-'
    slug="$(echo "$proj_id" | awk -F '-' '{print $NF}')"
    [ -z "$slug" ] && slug="$proj_id"
    dst="$VAULT_CARDS/$slug"

    if [ -e "$dst" ]; then
      echo "skip: vault card dir $dst already exists"
      continue
    fi

    echo "move:    $mem → $dst"
    run "mv \"$mem\" \"$dst\""
    echo "symlink: $mem → $dst"
    run "ln -s \"$dst\" \"$mem\""
  done
fi

#---------------------------------------------------------------- format upgrade
announce "upgrading memory files to full wiki format"

run "/usr/bin/python3 \"$SCRIPTS/upgrade_memory_format.py\" --dir \"$VAULT_CARDS\" --memory-type memory-card --skip-index"
run "/usr/bin/python3 \"$SCRIPTS/upgrade_memory_format.py\" --dir \"$VAULT_MIND\" --memory-type mind-file --skip-index"

#---------------------------------------------------------------- log entry
announce "appending entry to ~/wiki/log.md"

if [ "$DRY" = "0" ]; then
  {
    printf '\n## [%s] migrate | memory-consolidation\n\n' "$TODAY"
    printf '%s\n' "Moved ~/.claude/mind (excluding john/) and per-project auto-memory dirs into ~/wiki/memory/."
    printf '%s\n' "Originals replaced with symlinks back into the vault. Files upgraded to full wiki page format (status: draft)."
    printf '%s\n' "Run timestamp: ${TS}."
  } >> "$LOG_FILE"
  echo "logged to $LOG_FILE"
fi

announce "migrate_memory.sh done"
