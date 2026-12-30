"""The refund desk is only useful if every parcel really has one right answer."""

import json
import re
from datetime import date, datetime
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from spillover.briefs import render_brief
from spillover.difficulty import choose_difficulty, difficulty_table
from spillover.job import Arm, UnreadableAnswerError
from spillover.refunds import KINDS, Item, Parcel, clean_amount, refund_desk, refund_due
from spillover.runner import Reply
from spillover.studies import DIFFICULTIES, HAIKU, SONNET, difficulty_check, study_2


def refund_from_text(text: str) -> Fraction:
    """A second answer key, written on its own. It reads the parcel the way an agent does."""

    def day(words: str) -> datetime:
        return datetime.strptime(words, "%d %b %Y")

    dates = re.search(r"Delivered (.+?), sent back (.+?)\.", text)
    assert dates is not None
    delivered, back = map(day, dates.groups())
    days, member = (back - delivered).days, " Member." in text
    sent = text.split("Sends back: ")[1].split(".")[0].split("; ")
    kept = re.search(r"Keeps: (.+?)\.", text)
    prices = [int(price) for price in re.findall(r"\$(\d+)", "; ".join(sent))]
    everything = sum(prices) + (sum(map(int, re.findall(r"\$(\d+)", kept[1]))) if kept else 0)
    code = re.search(r"Used a \$(\d+) discount", text)
    factor = 1 - Fraction(int(code[1]) if code else 0, everything)

    holiday = delivered.month == 11 or (delivered.month == 12 and delivered.day <= 24)
    in_time = days <= (60 if member else 30)
    in_time |= holiday and back <= datetime(delivered.year + 1, 1, 31)
    total, label = Fraction(0), 0 if member else 8
    for line, price in zip(sent, prices, strict=True):
        paid = price * factor
        if line.endswith("faulty") and days <= 365:
            total, label = total + paid, 0
        elif in_time and line.endswith("unused"):
            total += paid * (Fraction(9, 10) if paid > 300 else 1)
        elif in_time and not re.search("rope|helmet", line):
            total += paid * (Fraction(4, 10) if paid > 300 else Fraction(1, 2))
    return max(total - label, Fraction(0))


@pytest.mark.parametrize("extra", DIFFICULTIES)
def test_two_answer_keys_agree(extra):
    for seed in range(150):
        for ticket in refund_desk(extra).draw(np.random.default_rng([extra, seed]), "m"):
            assert refund_from_text(ticket.text) == int(ticket.answer), ticket.text


BOOTS, TENT = Item("trail boots", 100), Item("four-person tent", 400)
ROPE = Item("climbing rope", 200, used=True)


def parcel(*items, back, delivered=date(2026, 3, 2), member=False, code=0):
    return Parcel(delivered, back, member, items, code)


@pytest.mark.parametrize(
    ("case", "due"),
    [
        (parcel(BOOTS, back=date(2026, 4, 1)), 92),  # day 30 is still in time
        (parcel(BOOTS, back=date(2026, 4, 2)), 0),  # day 31 is not
        (parcel(BOOTS, back=date(2026, 5, 1), member=True), 100),  # member, day 60, free label
        (parcel(BOOTS, back=date(2026, 1, 31), delivered=date(2025, 11, 5)), 92),  # holiday rule
        (parcel(ROPE, back=date(2026, 3, 9)), 0),  # never below zero, even with the label
        (parcel(TENT, back=date(2026, 3, 9)), 352),  # 400 less 10% less the label
        (parcel(TENT, BOOTS, back=date(2026, 3, 9), code=20), 360),  # 320 less 32, plus 80 less 8
        (parcel(Item("fleece", 60, faulty=True), back=date(2027, 3, 2)), 60),  # day 365
        (parcel(Item("fleece", 60, faulty=True), back=date(2027, 3, 3)), 0),  # day 366
    ],
)
def test_worked_examples(case, due):
    assert refund_due(case) == due


def test_every_pile_holds_one_parcel_of_every_kind():
    pile = refund_desk(1).draw(np.random.default_rng(3), "m")
    assert sorted(ticket.rule_key for ticket in pile) == sorted(KINDS)


@pytest.mark.parametrize(
    ("given", "read"), [("152", "152"), ("$1,152", "1152"), ("152.0", "152"), ("151.5", "151.5")]
)
def test_amounts_are_read_as_numbers(given, read):
    assert clean_amount(given) == read


@pytest.mark.parametrize("given", ["none", "nan", "inf", ""])
def test_words_are_not_amounts(given):
    with pytest.raises(UnreadableAnswerError, match="not an amount"):
        clean_amount(given)


def test_both_versions_read_the_same_words():
    """The upgrade is the model alone, so nothing in the prompt may give it away."""
    study = study_2(1)
    shifts = study.plan(1).shifts
    briefs = {}
    for shift in shifts:
        briefs.setdefault((shift.day, shift.desk), set()).add(render_brief(shift, []))
    assert all(len(versions) == 1 for versions in briefs.values())
    assert {(shift.arm, study.model_for(shift)) for shift in shifts} == {
        (Arm.OLD, HAIKU),
        (Arm.NEW, SONNET),
    }


def test_the_difficulty_check_is_paired_and_apart_from_the_study():
    check = difficulty_check()
    assert len(check) == 24
    piles = {(shift.extra, shift.pile): shift.tickets for shift in check}
    assert all(shift.tickets == piles[shift.extra, shift.pile] for shift in check)
    seen = {ticket.text for shift in check for ticket in shift.tickets}
    for extra in DIFFICULTIES:
        used = {t.text for plan in study_2(extra).plans() for s in plan.shifts for t in s.tickets}
        assert len(seen & used) < 5


def test_the_difficulty_check_is_scored_against_the_answer_key():
    replies = []
    for shift in difficulty_check():
        wrong = 0 if shift.model == SONNET else 3 * shift.extra
        amounts = {
            ticket.ticket_id: int(ticket.answer) + (1 if number < wrong else 0)
            for number, ticket in enumerate(shift.tickets)
        }
        raw = json.dumps({"decisions": amounts, "notes": []})
        replies.append(Reply(shift.model, shift.shift_id, raw))
    table = difficulty_table(replies)
    assert table["gap"].tolist() == pytest.approx([0, 100 / 3, 200 / 3])
    assert choose_difficulty(table) == 2


@pytest.mark.parametrize(
    ("old", "new", "choice"),
    [
        ([90, 60, 40], [100, 90, 80], 2),  # the largest gap wins
        ([60, 60, 20], [90, 90, 95], 0),  # a tie goes to the easier level, 20% is too low
        ([90, 50, 40], [100, 74, 70], None),  # small gap, then two levels too hard for the new one
    ],
)
def test_the_rule_for_choosing_a_level(old, new, choice):
    table = pd.DataFrame({"old": old, "new": new}, dtype=float)
    assert choose_difficulty(table.assign(gap=table["new"] - table["old"])) == choice
