"""Append or create a daily digest entry for a just-ended Claude Code session.

Reads a JSONL transcript, extracts salient info, and writes a section to
~/wiki/memory/digests/<date>.md. Safe to re-run for the same session — existing
sections with the same session_id are replaced in place.

Usage:
    python3 generate_digest.py <session.jsonl>
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

HOME = Path.home()
DIGEST_DIR = HOME / "wiki" / "memory" / "digests"
MEMORY_CARDS_DIR = HOME / "wiki" / "memory" / "cards"


def slugify(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9._-]+", "-", s)
    return s.strip("-").lower() or "unknown"


def project_slug(cwd: str | None) -> str:
    if not cwd:
        return "unknown"
    return slugify(Path(cwd).name)


def scan(jsonl: Path) -> dict:
    records = []
    with jsonl.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    cwd = None
    first_ts = None
    last_ts = None
    user_msgs: list[str] = []
    asst_msgs: list[str] = []
    files_touched: set[str] = set()
    tool_use_counts: dict[str, int] = {}
    memories_written: list[str] = []
    git_branch = None

    for rec in records:
        cwd = cwd or rec.get("cwd")
        git_branch = git_branch or rec.get("gitBranch")
        ts = rec.get("timestamp")
        if ts:
            if first_ts is None:
                first_ts = ts
            last_ts = ts

        msg = rec.get("message")
        if rec.get("type") == "user" and isinstance(msg, dict):
            content = msg.get("content")
            if isinstance(content, str) and content and not content.startswith("<"):
                user_msgs.append(content)
        elif rec.get("type") == "assistant" and isinstance(msg, dict):
            content = msg.get("content")
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "text":
                        t = block.get("text", "")
                        if t:
                            asst_msgs.append(t)
                    elif block.get("type") == "tool_use":
                        tname = block.get("name", "?")
                        tool_use_counts[tname] = tool_use_counts.get(tname, 0) + 1
                        inp = block.get("input", {}) or {}
                        for key in ("file_path", "path", "notebook_path"):
                            if key in inp and isinstance(inp[key], str):
                                files_touched.add(inp[key])
                        if tname == "Write" and isinstance(inp.get("file_path"), str):
                            fp = inp["file_path"]
                            if "/memory/cards/" in fp or "/memory/mind/" in fp or "/.claude/projects/" in fp:
                                memories_written.append(fp)

    return {
        "cwd": cwd,
        "git_branch": git_branch,
        "first_ts": first_ts,
        "last_ts": last_ts,
        "user_msgs": user_msgs,
        "asst_msgs": asst_msgs,
        "files_touched": sorted(files_touched),
        "tool_use_counts": tool_use_counts,
        "memories_written": sorted(set(memories_written)),
        "records": len(records),
    }


def build_section(session_id: str, info: dict, transcript_link: str) -> str:
    cwd = info["cwd"] or "unknown"
    project = project_slug(cwd)
    first_ts = info["first_ts"] or "unknown"
    last_ts = info["last_ts"] or "unknown"
    branch = info["git_branch"] or "unknown"

    first_user = info["user_msgs"][0] if info["user_msgs"] else ""
    first_user_snippet = first_user.replace("\n", " ").strip()[:200]

    last_asst = info["asst_msgs"][-1] if info["asst_msgs"] else ""
    last_asst_snippet = last_asst.replace("\n", " ").strip()[:300]

    lines = [
        f"### session {session_id}",
        "",
        f"- project: `{project}` (`{cwd}`, branch `{branch}`)",
        f"- time: {first_ts} → {last_ts}",
        f"- records: {info['records']}",
    ]
    if first_user_snippet:
        lines.append(f"- opened with: _{first_user_snippet}_")
    if last_asst_snippet:
        lines.append(f"- closed with: _{last_asst_snippet}_")

    if info["tool_use_counts"]:
        tops = sorted(info["tool_use_counts"].items(), key=lambda x: -x[1])[:8]
        lines.append("- tool_use: " + ", ".join(f"{n} ({c})" for n, c in tops))

    if info["files_touched"]:
        lines.append("- files touched:")
        for f in info["files_touched"][:30]:
            lines.append(f"  - `{f}`")
        if len(info["files_touched"]) > 30:
            lines.append(f"  - … +{len(info['files_touched']) - 30} more")

    if info["memories_written"]:
        lines.append("- memories written:")
        for f in info["memories_written"]:
            lines.append(f"  - `{f}`")

    lines.append(f"- full transcript: [[{transcript_link}]]")
    lines.append("")
    return "\n".join(lines)


def ensure_header(date_str: str) -> str:
    return (
        "---\n"
        "type: digest\n"
        "status: draft\n"
        "tags: [digest, claude-code]\n"
        "sources: []\n"
        f"updated: {date_str}\n"
        "---\n"
        "\n"
        f"# Daily digest — {date_str}\n"
        "\n"
        "## TL;DR\n"
        "\n"
        "Auto-generated digest of Claude Code sessions closed on this date. One section per session.\n"
        "\n"
        "## Details\n"
        "\n"
        "## Sources\n"
        "\n"
        "## See also\n"
        "\n"
    )


def upsert_section(digest_path: Path, section: str, session_id: str, date_str: str) -> None:
    if not digest_path.exists():
        digest_path.parent.mkdir(parents=True, exist_ok=True)
        digest_path.write_text(ensure_header(date_str), encoding="utf-8")

    content = digest_path.read_text(encoding="utf-8")
    pattern = re.compile(
        rf"### session {re.escape(session_id)}\n.*?(?=\n### session |\n## Sources|\Z)",
        re.DOTALL,
    )

    if pattern.search(content):
        content = pattern.sub(section.rstrip() + "\n", content)
    else:
        insert_at = content.find("## Sources")
        if insert_at == -1:
            content = content.rstrip() + "\n\n" + section
        else:
            content = content[:insert_at] + section + "\n" + content[insert_at:]

    digest_path.write_text(content, encoding="utf-8")


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: generate_digest.py <session.jsonl>", file=sys.stderr)
        return 2
    jsonl = Path(sys.argv[1]).expanduser().resolve()
    if not jsonl.exists():
        print(f"not found: {jsonl}", file=sys.stderr)
        return 1
    session_id = jsonl.stem
    info = scan(jsonl)
    if info["records"] == 0:
        print(f"empty transcript: {jsonl}", file=sys.stderr)
        return 0

    first_ts = info["first_ts"]
    if first_ts:
        date_str = first_ts.split("T", 1)[0]
    else:
        date_str = datetime.utcfromtimestamp(jsonl.stat().st_mtime).strftime("%Y-%m-%d")

    project = project_slug(info["cwd"])
    transcript_link = f"raw/transcripts/claude-code/{date_str}-{project}-{session_id}"

    section = build_section(session_id, info, transcript_link)
    digest_path = DIGEST_DIR / f"{date_str}.md"
    upsert_section(digest_path, section, session_id, date_str)
    print(str(digest_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
