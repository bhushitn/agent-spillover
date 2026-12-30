"""The desk with printed rules: every parcel has one right answer."""

import re
from datetime import date, datetime
from fractions import Fraction

import numpy as np
import pytest

from spillover.job import UnreadableAnswerError
from spillover.refunds import KINDS, Item, Parcel, clean_amount, refund_desk, refund_due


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


@pytest.mark.parametrize("extra", (0, 1, 2))
def test_two_answer_keys_agree(extra):
    for seed in range(150):
        for ticket in refund_desk(extra).draw(np.random.default_rng([extra, seed]), "m").tickets:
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
    pile = refund_desk(1).draw(np.random.default_rng(3), "m").tickets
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
