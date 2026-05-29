# Wiki Schema

## 1. Purpose & Three Layers

This wiki is your persistent second brain. Three layers:
- **raw/** — immutable source documents. Never edited after ingest.
- **wiki pages** — LLM-maintained synthesis: sources/, entities/, concepts/, syntheses/, queries/.
- **schema** — this file (CLAUDE.md / AGENTS.md). Co-evolved with the vault owner.

## 2. User Preferences

- No emojis. No AI cliches ("certainly", "great question", "I'd be happy to"). No diacritics in prose.
- Direct writing. Cite specific pages with [[wikilinks]], not bare URLs.
- The vault owner reviews before any page is marked `status: live`.

## 3. Directory Conventions

| Dir | What belongs here |
|---|---|
| `raw/<type>/` | Original source: drop it here, never edit it |
| `sources/` | One page per raw doc — summary, key claims, verdict |
| `entities/` | A specific thing: person, org, project, product, place |
| `concepts/` | An idea, pattern, theory, or framework |
| `syntheses/` | Cross-cutting analysis across ≥2 sources or entities |
| `queries/` | A notable question + its answer (filed for reuse) |
| `memory/` | Claude's operational memory: `cards/`, `mind/`, `digests/`. See `memory/CLAUDE.md` for the subschema. |
| `raw/transcripts/claude-code/` | Full Claude Code session transcripts converted from JSONL. Immutable. |

Heuristic: if the page is about *one named thing*, it's an entity. If it's about *an idea that applies across things*, it's a concept.

## 4. Page Format

Every wiki page (not raw/, not log.md / index.md) uses this structure:

```yaml
---
type: source|entity|concept|synthesis|query
status: draft|live|parked|archived
tags: []
sources: []          # [[wikilinks]] to sources/ pages that support claims
updated: YYYY-MM-DD
---
```

```markdown
# Title

## TL;DR
1–3 sentences. The thing that matters most.

## Details
Substance. Use H3 subsections as needed. Cite with [[wikilinks]].

## Sources
- [[sources/slug]] — one-sentence note on what this source contributed

## See also
- [[entities/related]] — why related
```

Use `[[wikilinks]]` for all internal cross-references. Never use relative markdown links for pages that exist in the wiki.

## 5. Ingest Workflow

1. Place the source file in `raw/<type>/filename.ext`. Do not alter it.
2. Read it fully.
3. Discuss key takeaways with the vault owner — do not assume what matters.
4. Write `sources/<slug>.md` (type: source). One page per source, canonical forever.
5. Create or update affected `entities/` and `concepts/` pages. Add backlinks both ways.
6. Update `index.md`: add listing under the correct section.
7. Append to `log.md`: `## [YYYY-MM-DD] ingest | <title>` + 2–5 line summary.

## 6. Query Workflow

1. Scan `index.md` for obviously relevant pages.
2. If not obvious: `qmd search "..."` or `qmd vsearch "..."` for semantic matches.
3. Read relevant pages in full.
4. Synthesize with citations using `[[wikilinks]]`.
5. Offer to file the answer into `queries/<slug>.md` or promote a pattern to `syntheses/`.

## 7. Lint Workflow

Run on explicit `lint` request only. Check for:
- Contradictions between pages (claim A says X, claim B says ¬X)
- Stale claims with an `updated:` date > 6 months ago
- Orphan pages (no inbound wikilinks)
- Missing cross-refs (page mentions a name that has an entity page, but no link)
- Entity stubs (name appears ≥3 times across the wiki, no entity page exists)
- Gaps worth a web search (claim depends on data that may have changed)

Append a `## [YYYY-MM-DD] lint | <scope>` entry to `log.md` summarizing findings.

## 8. Log Format

```
## [YYYY-MM-DD] <op> | <title>

<2–5 lines: what was done, what changed, anything notable>
```

`<op>` ∈ {ingest, query, lint, refactor}

Parse recent ops: `grep "^## \[" ~/wiki/log.md | tail -20`

## 9. Never Do

- Write to or edit anything under `raw/`. It is immutable after placement.
- Rewrite `sources/*` pages. They are canonical per source. Corrections to *analysis* go into entity/concept pages.
- Hallucinate citations. If a claim lacks a source, mark it `<!-- [unsourced] -->` and flag it.
- Touch `~/.claude/mind/john/` from inside the wiki context.
- Push to any remote without the vault owner's explicit instruction.

## 10. qmd Usage

qmd is the search backend (hybrid BM25 + vector). Installed at `$(command -v qmd)`.

- **Small, keyword queries**: scan `index.md` directly first.
- **Semantic / cross-domain questions**: `qmd vsearch "..."` or `qmd query "..."` (hybrid with LLM expansion).
- **Re-index after bulk changes**: `qmd update` (runs across all collections).
- **Refresh vector embeddings**: `qmd embed` (needed for `qmd vsearch` / `qmd query`).
- **MCP**: when Claude Code is invoked with `--mcp`, qmd tools are available directly.

CLI cheat sheet:
```
qmd search "term"         # BM25 full-text
qmd vsearch "concept"     # vector semantic
qmd query "question"      # hybrid + LLM expansion
qmd update                # re-index all collections
qmd embed                 # refresh vector embeddings
qmd status                # index + collection health
```

## 11. Obsidian MCP

**Decision rule:** use qmd for search-first tasks (note finding, keyword lookup, long sessions where Obsidian may be closed). Use the obsidian MCP when the task needs Dataview queries, canonical resolved backlinks, or surfacing a note into the vault owner's active Obsidian view.

**Prerequisite:** Obsidian must be running with the Local REST API plugin active (127.0.0.1:27123). API key should be stored in a local `.env` file (gitignored) and referenced via the `${OBSIDIAN_API_KEY}` env var.

**Usage examples:**

1. Recently modified notes (Dataview query via MCP):
   ```
   TABLE file.mtime FROM "" SORT file.mtime DESC LIMIT 10
   ```

2. Resolved backlinks for a page (what links to `entities/jobmap`):
   Use `mcp__obsidian__get_file_contents` on the target path, then query `/api/search/simple/` with the page name to get Obsidian's canonical backlink list.

3. Append to today's daily note via PATCH:
   ```
   PATCH /vault/daily/2026-04-17.md
   Content-Insertion-Position: end
   body: "\n## New section\ncontent here"
   ```

**obsidian:// URI helpers** (open in Obsidian from a terminal or external trigger):
- Open note: `obsidian://open?vault=wiki&file=concepts%2F20-20-20-formula`
- Search: `obsidian://search?vault=wiki&query=twin+cycles`
- Graph view: `obsidian://graph?vault=wiki&file=entities%2Fjobmap`

**Smoke test after setup:**
```bash
curl http://127.0.0.1:27123/vault/ -H "Authorization: Bearer $OBSIDIAN_API_KEY"
```
Should return the vault file list as JSON.

## 12. Memory Subtree

Everything Claude remembers on this machine lives under `~/wiki/memory/` so the second brain has the full picture. The subtree has its own operational rules (draft status by default, skips the `live` review gate for auto-writes). See `~/wiki/memory/CLAUDE.md` for the schema.

- `memory/cards/<project-slug>/` — per-project auto-memory cards, symlinked from `~/.claude/projects/<id>/memory`.
- `memory/mind/` — `SOUL.md`, `USER.md`, `MEMORY.md`, `daily/`, `projects/`, `reference/`, `conversation-log.md`. Symlinked from `~/.claude/mind/<item>`. Excludes `john/`.
- `memory/digests/<YYYY-MM-DD>.md` — daily session digests, appended by the `SessionEnd` hook at `~/.claude/hooks/wiki-digest/hook.sh`.
- `raw/transcripts/claude-code/<date>-<project>-<session>.md` — immutable session transcripts (JSONL → markdown), produced by the hook and by `scripts/backfill_transcripts.py`.

Memory pages default to `status: draft`. The `live` review gate in §5 does not apply to auto-writes; the vault owner promotes them manually, or the lint workflow surfaces promotion candidates.

## /dream frontmatter additions (2026-05-27)

`/dream` introduces three optional frontmatter fields beyond the base schema:

```yaml
provenance: dream|manual|hook    # who wrote this page
confidence: 0.0-1.0              # /dream's confidence in this fact
cloud_redacted: true|false       # default false; true hides from cloud_safe queries
```

Pages under `~/wiki/self/private/` get `cloud_redacted: true` by default. The retrieval daemon's `cloud_safe=true` mode filters these out before any cloud LLM call.

Pages with `status: draft` and `provenance: dream` live in `~/wiki/_dream-inbox/` until promoted via `/dream-review`.
