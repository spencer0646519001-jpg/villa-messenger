"""Blocks a commit that would put a real customer's name or phone number into
this PUBLIC repo.

A customer's name reached GitHub once (a real form reply pasted into a test
and a doc, 2026-08; cleaned with git filter-repo 2026-12-03). This hook makes
that mistake fail at commit time instead of being found three months later.

Where the names come from -- never from this repo, so the list itself is not
published:
  - every "聯絡人：<name>" in the private gold/candidate sets
    (../villa_eval_private/eval_v1/*.jsonl and eval_v2/*.jsonl)
  - ../villa_eval_private/pii_blocklist.txt, one extra string per line
    (add any name you spot that the heuristics above miss)

Phone numbers: any Taiwan mobile number in an added line, except the
homestay's own public number and the fake ones tests use.

Install (once per clone):  python scripts/check_no_customer_pii.py --install
Runs automatically as .git/hooks/pre-commit after that. Bypass only for a
false positive, and say why in the commit message.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_PRIVATE = _REPO.parent / "villa_eval_private"
_CONTACT_FIELD = re.compile(r"聯絡人\s*[:：]\s*([^\n\[\]]{2,6})")
_MOBILE = re.compile(r"(?<!\d)09\d{2}-?\d{3}-?\d{3}(?!\d)")
_ALLOWED_PHONES = {
    "0975639757",  # the homestay's own public contact number (tenant config)
    "0912345678",  # fake number used in tests
}
_NOT_NAMES = {"王小明", "要烤肉"}  # the placeholder name, and a heuristic false hit


# Both gold sets: v1 (Jun-Aug logs) and the v2 holdout (Sep-Nov logs).
_GOLD_FOLDERS = ("eval_v1", "eval_v2")


def blocked_names() -> set[str]:
    names: set[str] = set()
    for path in sorted(p for folder in _GOLD_FOLDERS for p in (_PRIVATE / folder).glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            texts = [h.get("content", "") for h in row.get("history") or [] if isinstance(h, dict)]
            texts.append(row.get("input") or "")
            for text in texts:
                names.update(m.group(1).strip() for m in _CONTACT_FIELD.finditer(text))
    extra = _PRIVATE / "pii_blocklist.txt"
    if extra.exists():
        names.update(
            s.strip() for s in extra.read_text(encoding="utf-8").splitlines() if s.strip() and not s.startswith("#")
        )
    return {n for n in names if len(n) >= 2 and n not in _NOT_NAMES}


def added_lines() -> list[tuple[str, str]]:
    diff = subprocess.run(
        ["git", "diff", "--cached", "--unified=0", "--no-color", "--diff-filter=ACMR"],
        cwd=_REPO, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    found, current = [], ""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++"):
            found.append((current, line[1:]))
    return found


def violations(lines: list[tuple[str, str]], names: set[str]) -> list[str]:
    problems = []
    for path, text in lines:
        for name in names:
            if name in text:
                problems.append(f"{path}: customer name {name[0]}{'*' * (len(name) - 1)}")
        for match in _MOBILE.finditer(text):
            if match.group().replace("-", "") not in _ALLOWED_PHONES:
                problems.append(f"{path}: phone number {match.group()[:4]}******")
    return problems


def install() -> None:
    hook = _REPO / ".git" / "hooks" / "pre-commit"
    hook.write_text(
        "#!/bin/sh\n"
        'exec python "$(git rev-parse --show-toplevel)/scripts/check_no_customer_pii.py"\n',
        encoding="utf-8",
        newline="\n",
    )
    print(f"installed {hook}")


def main(argv: list[str]) -> int:
    if "--install" in argv:
        install()
        return 0
    if not _PRIVATE.exists():
        print("[pii-check] ../villa_eval_private not found; name check skipped, phone check still runs")
    problems = violations(added_lines(), blocked_names())
    if not problems:
        return 0
    print("[pii-check] commit blocked -- this repo is public:", file=sys.stderr)
    for problem in sorted(set(problems)):
        print(f"  {problem}", file=sys.stderr)
    print("Replace with a placeholder ([GUEST_NAME] / [PHONE]) and commit again.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
