"""Upgrade an auto-memory card or mind file to the full wiki page format.

Input:  a markdown file with optional YAML frontmatter (auto-memory schema:
        name/description/type, body is freeform).
Output: the same file rewritten with wiki frontmatter (type/status/tags/sources/updated)
        and H2 sections (TL;DR, Details, Sources, See also).

Usage:
    python3 upgrade_memory_format.py <file.md> [--memory-type memory-card|mind-file|digest]
    python3 upgrade_memory_format.py --dir <directory> --memory-type memory-card

Idempotent: re-running on an already-upgraded file is a no-op.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.DOTALL)
AUTO_MEMORY_FIELDS = {"name", "description", "type"}


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    raw, body = m.group(1), m.group(2)
    meta: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    return meta, body.lstrip("\n")


def already_upgraded(meta: dict[str, str], body: str) -> bool:
    if "status" not in meta or "updated" not in meta:
        return False
    if "## TL;DR" not in body or "## Details" not in body:
        return False
    return True


def upgrade(path: Path, memory_type: str) -> bool:
    original = path.read_text(encoding="utf-8", errors="replace")
    meta, body = parse_frontmatter(original)

    if already_upgraded(meta, body):
        return False

    name = meta.get("name") or path.stem
    description = meta.get("description", "").strip()
    original_type = meta.get("type", memory_type)

    today = dt.date.today().isoformat()
    mtime = dt.date.fromtimestamp(path.stat().st_mtime).isoformat()

    wiki_meta = {
        "type": memory_type,
        "status": "draft",
        "tags": f"[{original_type}]" if original_type and original_type != memory_type else "[]",
        "sources": "[]",
        "updated": mtime or today,
        "name": name,
    }
    if description:
        wiki_meta["description"] = description

    body = body.strip()

    if body:
        first_line, _, rest = body.partition("\n")
        first_line = first_line.strip()
        rest = rest.strip()
    else:
        first_line, rest = "", ""

    if not first_line:
        tldr = description or f"Memory card `{name}`."
        details_body = body
    elif first_line.startswith("#"):
        tldr = description or first_line.lstrip("# ").strip()
        details_body = body
    else:
        tldr = first_line
        details_body = rest

    out: list[str] = []
    out.append("---")
    for k in ("type", "status", "tags", "sources", "updated", "name"):
        if k in wiki_meta:
            out.append(f"{k}: {wiki_meta[k]}")
    if "description" in wiki_meta:
        desc_escaped = wiki_meta["description"].replace("\n", " ")
        out.append(f"description: {desc_escaped}")
    out.append("---")
    out.append("")
    out.append(f"# {name}")
    out.append("")
    out.append("## TL;DR")
    out.append("")
    out.append(tldr)
    out.append("")
    out.append("## Details")
    out.append("")
    out.append(details_body or "_(no additional details)_")
    out.append("")
    out.append("## Sources")
    out.append("")
    out.append("- _(unsourced auto-memory write)_")
    out.append("")
    out.append("## See also")
    out.append("")
    out.append("- _(add wikilinks to related entities/concepts here)_")
    out.append("")

    path.write_text("\n".join(out), encoding="utf-8")
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", nargs="?", help="file to upgrade")
    ap.add_argument("--dir", help="upgrade every .md file under this directory")
    ap.add_argument(
        "--memory-type",
        default="memory-card",
        choices=["memory-card", "mind-file", "digest"],
    )
    ap.add_argument("--skip-index", action="store_true", help="skip files named MEMORY.md/index.md")
    args = ap.parse_args()

    paths: list[Path] = []
    if args.dir:
        root = Path(args.dir).expanduser()
        if not root.is_dir():
            print(f"not a directory: {root}", file=sys.stderr)
            return 1
        for p in root.rglob("*.md"):
            if args.skip_index and p.name.lower() in {"memory.md", "index.md", "readme.md", "claude.md"}:
                continue
            paths.append(p)
    elif args.target:
        paths.append(Path(args.target).expanduser())
    else:
        ap.print_usage(sys.stderr)
        return 2

    changed = 0
    for p in paths:
        if not p.is_file():
            continue
        try:
            if upgrade(p, args.memory_type):
                changed += 1
                print(f"upgraded: {p}")
            else:
                print(f"skipped:  {p}")
        except Exception as e:
            print(f"error on {p}: {e}", file=sys.stderr)
    print(f"total upgraded: {changed}/{len(paths)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
