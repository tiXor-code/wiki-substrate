# Memory Subtree Schema

This subtree holds everything Claude writes as memory on this machine. It lives inside the vault so the second brain has the full picture, but its operational rules differ from the curated wiki.

## Layout

| Path | Purpose | Write pattern |
|---|---|---|
| `memory/cards/<project-slug>/` | Per-project auto-memory cards. `<slug>` is the trailing segment of the Claude Code project id (e.g. `clawd`). | Written by the Claude Code auto-memory system. Path symlinked from `~/.claude/projects/<project>/memory`. |
| `memory/mind/` | Session-level mind: `SOUL.md`, `USER.md`, `MEMORY.md`, `daily/`, `projects/`, `reference/`, `conversation-log.md`. Excludes `john/` (stays at `~/.claude/mind/john/`). | Written by Claude and user. Paths symlinked from `~/.claude/mind/<item>`. |
| `memory/digests/<YYYY-MM-DD>.md` | One markdown file per day. Each section describes a closed Claude Code session (files touched, tool uses, memories written, opening/closing snippets). | Appended by the `SessionEnd` hook at `~/.claude/hooks/wiki-digest/hook.sh`. |
| `raw/transcripts/claude-code/<date>-<project>-<session-id>.md` | Full session transcripts, JSONL converted to markdown. Immutable after creation (follows `raw/` rules from the root wiki `CLAUDE.md`). | Written by the `SessionEnd` hook and by `scripts/backfill_transcripts.py`. |

## Page format

Every page under `memory/` uses the wiki page format from `~/wiki/CLAUDE.md` §4: frontmatter (`type/status/tags/sources/updated`) plus `## TL;DR`, `## Details`, `## Sources`, `## See also` sections. Allowed `type` values in this subtree:

- `memory-card` — auto-memory card.
- `mind-file` — session mind file (SOUL/USER/MEMORY/daily/...).
- `digest` — daily digest produced by the hook.

Raw transcripts under `raw/transcripts/claude-code/` use `type: source`.

## Status gate

Memory writes default to `status: draft`. They do **not** pass through the ingest review workflow in §5 of the root wiki `CLAUDE.md` — they land as draft cards automatically. The vault owner can promote a draft to `live` manually, or lint can surface promotion candidates.

## Auto-memory write rules

When Claude's auto-memory system writes a card (under `memory/cards/<project>/`) it must emit the full wiki format. The system prompt's default "name/description/type + freeform body" is upgraded at write time. See `~/.claude/CLAUDE.md` for the user-level instruction that enforces this.

## Never do

- Edit files under `memory/cards/` manually to rewrite history — they are Claude's working memory. If a card is wrong, write a correction with the updated file or delete it.
- Touch `~/.claude/mind/john/` from here. Guardrail unchanged from root `CLAUDE.md` §9.
- Rewrite `raw/transcripts/` after creation. They are immutable like every other `raw/` source.
