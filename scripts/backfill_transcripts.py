"""One-time batch: convert every JSONL under ~/.claude/projects/*/*.jsonl into
markdown inside ~/wiki/raw/transcripts/claude-code/. Parallelized and skip-if-exists.

Usage:
    python3 backfill_transcripts.py [--workers N] [--limit N] [--force]
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import sys
from pathlib import Path

HOME = Path.home()
SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

from transcript_to_md import convert, project_slug_from_cwd  # type: ignore  # noqa: E402

PROJECTS_DIR = HOME / ".claude" / "projects"
OUT_DIR = HOME / "wiki" / "raw" / "transcripts" / "claude-code"


def expected_output(jsonl: Path) -> Path:
    session_id = jsonl.stem
    cwd = None
    try:
        with jsonl.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"cwd"' in line:
                    import json
                    try:
                        rec = json.loads(line)
                        cwd = rec.get("cwd")
                        if cwd:
                            break
                    except json.JSONDecodeError:
                        continue
    except OSError:
        return OUT_DIR / f"unknown-{session_id}.md"

    import json
    first_ts = None
    try:
        with jsonl.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                    first_ts = rec.get("timestamp")
                    if first_ts:
                        break
                except json.JSONDecodeError:
                    continue
    except OSError:
        first_ts = None

    if first_ts:
        date_str = first_ts.split("T", 1)[0]
    else:
        from datetime import datetime
        date_str = datetime.utcfromtimestamp(jsonl.stat().st_mtime).strftime("%Y-%m-%d")
    project = project_slug_from_cwd(cwd)
    return OUT_DIR / f"{date_str}-{project}-{session_id}.md"


def process(jsonl: Path, force: bool) -> tuple[str, Path | None]:
    try:
        expected = expected_output(jsonl)
        if expected.exists() and not force:
            return ("skip", expected)
        out = convert(jsonl, OUT_DIR)
        return ("ok", out)
    except Exception as e:  # noqa: BLE001
        return (f"err:{e}", None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    jsonls = sorted(PROJECTS_DIR.glob("*/*.jsonl"))
    if args.limit:
        jsonls = jsonls[: args.limit]

    print(f"found {len(jsonls)} JSONL files → {OUT_DIR}", file=sys.stderr)

    ok = skip = err = 0
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(process, j, args.force): j for j in jsonls}
        for i, fut in enumerate(cf.as_completed(futures), 1):
            status, _out = fut.result()
            if status == "ok":
                ok += 1
            elif status == "skip":
                skip += 1
            else:
                err += 1
                print(f"[{i}] {status} {futures[fut]}", file=sys.stderr)
            if i % 50 == 0:
                print(f"  progress: {i}/{len(jsonls)} (ok={ok} skip={skip} err={err})", file=sys.stderr)

    print(f"done: ok={ok} skip={skip} err={err} total={len(jsonls)}", file=sys.stderr)
    return 0 if err == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
