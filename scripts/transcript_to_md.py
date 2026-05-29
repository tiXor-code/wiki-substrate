"""Convert a Claude Code JSONL session transcript into a single markdown file.

Usage:
    python3 transcript_to_md.py <session.jsonl> <out_dir>

Emits <out_dir>/<YYYY-MM-DD>-<project-slug>-<session-id>.md with frontmatter
following the wiki page schema (type: source, status: live).
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

TOOL_INPUT_PREVIEW = 500
TOOL_RESULT_PREVIEW = 1500


def slugify(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9._-]+", "-", s)
    return s.strip("-").lower() or "unknown"


def project_slug_from_cwd(cwd: str | None) -> str:
    if not cwd:
        return "unknown"
    p = Path(cwd)
    return slugify(p.name) or "unknown"


def extract_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "text":
                parts.append(block.get("text", ""))
            elif btype == "thinking":
                thinking = block.get("thinking") or ""
                if thinking:
                    parts.append(f"<thinking>\n{thinking}\n</thinking>")
        return "\n".join(p for p in parts if p)
    return ""


def extract_tool_uses(content) -> list[dict]:
    uses = []
    if not isinstance(content, list):
        return uses
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_use":
            uses.append({
                "name": block.get("name", "?"),
                "input": block.get("input", {}),
                "id": block.get("id", ""),
            })
    return uses


def extract_tool_results(content) -> list[dict]:
    results = []
    if not isinstance(content, list):
        return results
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_result":
            inner = block.get("content")
            if isinstance(inner, list):
                text = "\n".join(
                    c.get("text", "") for c in inner if isinstance(c, dict) and c.get("type") == "text"
                )
            else:
                text = str(inner or "")
            results.append({
                "tool_use_id": block.get("tool_use_id", ""),
                "is_error": bool(block.get("is_error")),
                "text": text,
            })
    return results


def truncate(s: str, limit: int) -> str:
    if len(s) <= limit:
        return s
    return s[:limit] + f"\n... [truncated {len(s) - limit} chars]"


def convert(jsonl_path: Path, out_dir: Path) -> Path | None:
    records = []
    with jsonl_path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    if not records:
        return None

    session_id = jsonl_path.stem
    first_ts = None
    last_ts = None
    cwd = None
    git_branch = None
    slug_meta = None
    version = None

    for rec in records:
        ts = rec.get("timestamp")
        if ts:
            if first_ts is None:
                first_ts = ts
            last_ts = ts
        cwd = cwd or rec.get("cwd")
        git_branch = git_branch or rec.get("gitBranch")
        slug_meta = slug_meta or rec.get("slug")
        version = version or rec.get("version")

    if first_ts:
        date_str = first_ts.split("T", 1)[0]
    else:
        date_str = datetime.utcfromtimestamp(jsonl_path.stat().st_mtime).strftime("%Y-%m-%d")

    project = project_slug_from_cwd(cwd)
    out_name = f"{date_str}-{project}-{session_id}.md"
    out_path = out_dir / out_name

    lines: list[str] = []
    lines.append("---")
    lines.append("type: source")
    lines.append("status: live")
    lines.append("tags: [transcript, claude-code]")
    lines.append("sources: []")
    lines.append(f"updated: {date_str}")
    lines.append("---")
    lines.append("")
    lines.append(f"# Claude Code session {session_id}")
    lines.append("")
    lines.append("## TL;DR")
    lines.append("")
    lines.append(f"Raw session transcript. Project `{project}`, started {first_ts or 'unknown'}.")
    lines.append("")
    lines.append("## Details")
    lines.append("")
    lines.append("### Session metadata")
    lines.append("")
    lines.append(f"- session_id: `{session_id}`")
    lines.append(f"- cwd: `{cwd or 'unknown'}`")
    lines.append(f"- git_branch: `{git_branch or 'unknown'}`")
    lines.append(f"- slug: `{slug_meta or 'unknown'}`")
    lines.append(f"- version: `{version or 'unknown'}`")
    lines.append(f"- first_ts: `{first_ts or 'unknown'}`")
    lines.append(f"- last_ts: `{last_ts or 'unknown'}`")
    lines.append(f"- records: {len(records)}")
    lines.append("")
    lines.append("### Conversation")
    lines.append("")

    turn_counter = 0
    for rec in records:
        rtype = rec.get("type")
        msg = rec.get("message")
        ts = rec.get("timestamp", "")
        short_ts = ts.split("T", 1)[1].split(".", 1)[0] if "T" in ts else ts

        if rtype == "user" and isinstance(msg, dict):
            text = extract_text(msg.get("content"))
            tool_results = extract_tool_results(msg.get("content"))
            if text:
                turn_counter += 1
                lines.append(f"#### [{short_ts}] user")
                lines.append("")
                lines.append(text)
                lines.append("")
            for tr in tool_results:
                marker = "tool_error" if tr["is_error"] else "tool_result"
                lines.append(f"<details><summary>{marker} {tr['tool_use_id']}</summary>")
                lines.append("")
                lines.append("```")
                lines.append(truncate(tr["text"], TOOL_RESULT_PREVIEW))
                lines.append("```")
                lines.append("")
                lines.append("</details>")
                lines.append("")
        elif rtype == "assistant" and isinstance(msg, dict):
            text = extract_text(msg.get("content"))
            tool_uses = extract_tool_uses(msg.get("content"))
            if text or tool_uses:
                turn_counter += 1
                lines.append(f"#### [{short_ts}] assistant")
                lines.append("")
                if text:
                    lines.append(text)
                    lines.append("")
                for tu in tool_uses:
                    try:
                        inp_str = json.dumps(tu["input"], ensure_ascii=False)
                    except (TypeError, ValueError):
                        inp_str = str(tu["input"])
                    lines.append(f"- **tool_use** `{tu['name']}` → {truncate(inp_str, TOOL_INPUT_PREVIEW)}")
                lines.append("")
        elif rtype == "summary":
            summary = rec.get("summary") or rec.get("content") or ""
            if summary:
                lines.append(f"> summary: {summary}")
                lines.append("")

    lines.append("")
    lines.append("## Sources")
    lines.append("")
    lines.append(f"- original JSONL: `{jsonl_path}`")
    lines.append("")
    lines.append("## See also")
    lines.append("")
    lines.append(f"- [[memory/digests/{date_str}]]")
    lines.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: transcript_to_md.py <session.jsonl> <out_dir>", file=sys.stderr)
        return 2
    jsonl = Path(sys.argv[1]).expanduser().resolve()
    out_dir = Path(sys.argv[2]).expanduser().resolve()
    if not jsonl.exists():
        print(f"not found: {jsonl}", file=sys.stderr)
        return 1
    result = convert(jsonl, out_dir)
    if result is None:
        print(f"empty or unreadable: {jsonl}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
