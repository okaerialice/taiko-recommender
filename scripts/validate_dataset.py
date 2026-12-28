#!/usr/bin/env python3
"""Validate data/recommend.json produced by scripts/build_dataset.py.

Usage:
    python scripts/validate_dataset.py [path/to/recommend.json]

Exit code 0 when the dataset is valid, 1 with a list of problems otherwise.
Standard library only; the unit tests and the Pages workflow use the same
validator so a broken dataset never gets deployed.
"""
import datetime
import json
import math
import os
import re
import sys

REQUIRED_ITEM_FIELDS = (
    "id", "title", "star", "mods", "lengthSec", "gameMode",
    "passRate", "netPP", "ppPerHour", "note", "url",
    "od", "totalHits", "monoStamina",
)
ALLOWED_MODS = {"NM", "HD", "HR", "DT"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_dataset(payload):
    """Return a list of human-readable problems (empty list means valid)."""
    problems = []
    if not isinstance(payload, dict):
        return ["payload is not a JSON object"]

    generated_at = payload.get("generatedAt")
    if not isinstance(generated_at, str) or not DATE_RE.match(generated_at):
        problems.append(f"generatedAt must be YYYY-MM-DD, got {generated_at!r}")
    else:
        try:
            datetime.date.fromisoformat(generated_at)
        except ValueError:
            problems.append(f"generatedAt is not a real date: {generated_at!r}")

    notice = payload.get("notice")
    if not isinstance(notice, str) or not notice.strip():
        problems.append("notice must be a non-empty string")

    items = payload.get("items")
    if not isinstance(items, list) or not items:
        return problems + ["items must be a non-empty list"]

    seen = set()
    for index, item in enumerate(items):
        prefix = f"items[{index}]"
        if not isinstance(item, dict):
            problems.append(f"{prefix} is not an object")
            continue
        missing = [field for field in REQUIRED_ITEM_FIELDS if field not in item]
        if missing:
            problems.append(f"{prefix} missing fields: {missing}")
            continue

        bid = item["id"]
        if not isinstance(bid, int) or isinstance(bid, bool) or bid <= 0:
            problems.append(f"{prefix}.id invalid: {bid!r}")

        title = item["title"]
        if not isinstance(title, str) or not title.strip():
            problems.append(f"{prefix}.title must be a non-empty string")

        star = item["star"]
        if not _is_number(star) or not (0 < star <= 20):
            problems.append(f"{prefix}.star out of range: {star!r}")

        mods = item["mods"]
        if not isinstance(mods, list) or not mods or not all(isinstance(m, str) for m in mods):
            problems.append(f"{prefix}.mods must be a non-empty list of strings")
            mods = []
        unknown = [m for m in mods if m not in ALLOWED_MODS]
        if unknown:
            problems.append(f"{prefix}.mods contains unsupported values: {unknown}")
        elif len(mods) != len(set(mods)):
            problems.append(f"{prefix}.mods contains duplicate mods: {mods}")
        elif mods != ["NM"] and "NM" in mods:
            problems.append(f"{prefix}.mods cannot combine NM with other mods: {mods}")

        length = item["lengthSec"]
        if not isinstance(length, int) or isinstance(length, bool) or length <= 0:
            problems.append(f"{prefix}.lengthSec invalid: {length!r}")

        mode = item["gameMode"]
        if mode not in (0, 1, 2, 3):
            problems.append(f"{prefix}.gameMode invalid: {mode!r}")

        pass_rate = item["passRate"]
        if not _is_number(pass_rate) or not (0 <= pass_rate <= 1):
            problems.append(f"{prefix}.passRate out of range: {pass_rate!r}")

        net_pp = item["netPP"]
        if not _is_number(net_pp) or net_pp <= 0:
            problems.append(f"{prefix}.netPP must be > 0: {net_pp!r}")

        pph = item["ppPerHour"]
        if not _is_number(pph) or pph <= 0:
            problems.append(f"{prefix}.ppPerHour must be > 0: {pph!r}")
        elif isinstance(length, int) and length > 0 and _is_number(net_pp):
            play_sec = length / (1.5 if "DT" in mods else 1.0)
            expected = round(net_pp * 3600.0 / max(60.0, play_sec), 1)
            # netPP is stored rounded to 1 decimal; allow its rounding error
            # (up to 0.05 PP) plus the ppPerHour rounding itself.
            tolerance = 0.11 + 0.05 * 3600.0 / max(60.0, play_sec)
            if abs(pph - expected) > tolerance:
                problems.append(
                    f"{prefix}.ppPerHour={pph} inconsistent with netPP/length (expected ~{expected})")

        note = item["note"]
        if not isinstance(note, str) or not note.strip():
            problems.append(f"{prefix}.note must be a non-empty string")

        url = item["url"]
        if url != f"https://osu.ppy.sh/beatmaps/{bid}":
            problems.append(f"{prefix}.url must be https://osu.ppy.sh/beatmaps/{bid}, got {url!r}")

        od = item["od"]
        if not _is_number(od) or not (0 <= od <= 10):
            problems.append(f"{prefix}.od out of range: {od!r}")

        total_hits = item["totalHits"]
        if not isinstance(total_hits, int) or isinstance(total_hits, bool) or total_hits <= 0:
            problems.append(f"{prefix}.totalHits invalid: {total_hits!r}")

        mono = item["monoStamina"]
        if not _is_number(mono) or not (0 <= mono <= 1):
            problems.append(f"{prefix}.monoStamina out of range: {mono!r}")

        key = (bid, tuple(sorted(mods)))
        if key in seen:
            problems.append(f"{prefix} duplicate (id, mods) pair: {key}")
        seen.add(key)

    return problems


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = argv[0] if argv else os.path.join(root, "data", "recommend.json")
    with open(path, encoding="utf-8") as fd:
        payload = json.load(fd)
    problems = validate_dataset(payload)
    if problems:
        print(f"INVALID {path}: {len(problems)} problem(s)")
        for problem in problems[:50]:
            print(" -", problem)
        return 1
    items = payload["items"]
    maps = {item["id"] for item in items}
    print(f"OK {path}: {len(items)} items over {len(maps)} beatmaps, "
          f"generatedAt={payload.get('generatedAt')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
