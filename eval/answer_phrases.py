"""Measure how the LLM (TYPE_8) reads replies to the bot's own questions,
before any phrasing list is removed (docs/design_answer_interpretation_llm_2026-12.md).

    python -m eval.answer_phrases --llm prod --runs 3

Every phrase has one correct outcome. A miss is either SAFE (the bot reads
nothing and asks again / hands over) or WRONG (it acts on the opposite or a
different answer). Pass bar: every phrase the old word lists covered is right
in every run, and no phrase is ever WRONG.

Calls the real API; not part of pytest.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date

from app.domain.llm_fallback import judge_question_answer
from app.domain.question_answers import read_room_suggestion_reply
from app.domain.reply_templates import render_date_range_choice_message, render_missing_room_count_message
from eval.llm import LLM_CHOICES, build_eval_llm, is_valid_choice

OTHER = "other"  # not an answer the bot acts on -- the safe miss

# 14 位、客人開 3 間 -> "建議開 4 房,需要為您改成 4 房報價嗎?"
# (phrase, outcome, covered by the old word lists)
SUGGESTION = [
    *[(p, "accept", True) for p in (
        "好", "好的", "好喔", "好啊", "好呀", "好唷", "好啦", "可以", "可以的", "可", "ok", "okay", "對", "是",
        "是的", "沒問題", "麻煩了", "麻煩你", "麻煩您", "嗯", "嗯嗯", "恩", "要", "好 謝謝", "4", "4間", "開4房",
    )],
    *[(p, "accept", False) for p in (
        "OK der", "行", "好啊那就這樣", "那就4間吧", "就照你說的", "改4房", "好的麻煩改成4房", "可以啊謝謝",
    )],
    *[(p, "decline", True) for p in (
        "不要", "不用", "不需要", "不", "否", "不了", "不用了", "不要了", "不需要了", "維持", "照原本",
        "就3間", "3間就好", "維持3間",
    )],
    *[(p, "decline", False) for p in (
        "還是3間好了", "不用改", "3間擠一下就好", "我們擠一擠沒關係", "先不用", "不用喔謝謝",
    )],
    *[(p, OTHER, False) for p in ("好像有點貴", "請問有停車位嗎", "哈哈", "我問一下朋友", "我們14人，我先問朋友")],
]

# 7 位 -> "請問您想開幾間房呢?" (room_count)
ROOM_COUNT = [
    ("開3房", 3), ("兩間", 2), ("三間", 3), ("2間就好", 2), ("全部", 4), ("全開", 4), ("包棟", 4),
    ("4人房2間 2人房2間", 4), ("開4/4 2間", 2), ("看你們建議", OTHER), ("都可以", OTHER), ("有停車位嗎", OTHER),
]

# "看到您填了兩組日期(8/24-8/26、8/25-8/27),請問最後想選哪一組呢?"
PICK_STAY = [
    ("第一組", 1), ("第一個", 1), ("前面那個", 1), ("8/24那組", 1), ("後面那組", 2), ("第二組", 2),
    ("8/25那組", 2), ("都可以", OTHER), ("還在考慮", OTHER),
]


def _suggestion(text: str, provider) -> str:
    return read_room_suggestion_reply(
        raw_text=text, guest_count=14, room_count=3, suggested=4,
        provider=provider, tenant_id=1, reference_year=date.today().year,
    ) or OTHER


def _room_count(text: str, provider):
    answer = judge_question_answer(
        question=render_missing_room_count_message(), facts="本館共 4 間房;已知人數:7 位",
        raw_text=text, reference_year=date.today().year, tenant_id=1, provider=provider,
    )
    if answer is None or answer.answer != "value" or answer.room_count is None:
        return OTHER
    return answer.room_count


def _pick_stay(text: str, provider):
    answer = judge_question_answer(
        question=render_date_range_choice_message(ranges=["8/24-8/26", "8/25-8/27"], vague_guests=None),
        facts="", raw_text=text, reference_year=date.today().year, tenant_id=1, provider=provider,
    )
    if answer is None or answer.answer != "value" or answer.stay_choice not in (1, 2):
        return OTHER
    return answer.stay_choice


def measure(provider, runs: int) -> dict:
    groups = [
        ("建議房數", [(t, e, c) for t, e, c in SUGGESTION], _suggestion),
        ("問房數", [(t, e, False) for t, e in ROOM_COUNT], _room_count),
        ("選日期", [(t, e, False) for t, e in PICK_STAY], _pick_stay),
    ]
    rows, tally = [], Counter()
    for group, phrases, read in groups:
        for text, expected, covered in phrases:
            got = [read(text, provider) for _ in range(runs)]
            wrong = sum(1 for g in got if g != expected and g != OTHER)
            safe = sum(1 for g in got if g != expected and g == OTHER)
            tally["runs"] += runs
            tally["right"] += runs - wrong - safe
            tally["wrong"] += wrong
            tally["safe"] += safe
            if covered and (wrong or safe):
                tally["covered_missed"] += 1
            rows.append((group, text, expected, got, covered))
    return {"rows": rows, "tally": tally}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", default="prod", help=f"{LLM_CHOICES} or model:<id>")
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    if not is_valid_choice(args.llm) or args.llm == "none":
        raise SystemExit("needs a real LLM")
    result = measure(build_eval_llm(args.llm).provider, args.runs)
    for group, text, expected, got, covered in result["rows"]:
        mark = "OK " if all(g == expected for g in got) else ("BAD" if any(g not in (expected, OTHER) for g in got) else "safe")
        print(f"{mark} [{group}] {text!r:24} expect={expected!s:8} got={got}{'  (old list)' if covered else ''}")
    t = result["tally"]
    print(f"\nright {t['right']}/{t['runs']}  safe-miss {t['safe']}  WRONG {t['wrong']}  old-list phrases missed {t['covered_missed']}")


if __name__ == "__main__":
    main()
