"""Study 2, first version of the refund desk. Used in the first difficulty check only.

Both models got every parcel right, so ``habits`` replaced it before the study began. It stays here
because the check has to be reproducible.

Every parcel is worth one exact amount under the shop's rules.

In Study 1 the upgrade was a list of answers, which a colleague can copy into a note. Here both
agents have the same rules and the upgrade is a better model, so there is nothing to copy. What an
agent can still write down is a tip about a rule that is easy to get wrong.

Prices and discounts are chosen so that every refund is a whole number of dollars.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, timedelta
from functools import partial

import numpy as np

from spillover.job import (
    Arm,
    Job,
    Pile,
    Ticket,
    UnreadableAnswerError,
    notebook_section,
    notes_request,
)

RULEBOOK = """\
1. A parcel can be sent back within 30 days of delivery, or 60 days for members. The day after \
delivery is day 1.
2. A parcel delivered from 1 November to 24 December can also be sent back until 31 January, if \
that is later.
3. Outside these limits the refund is $0, except for faulty items (rule 7).
4. An unused item gets back the full amount paid. A used item gets back half.
5. A used rope or a used helmet gets back nothing.
6. If the amount paid for an item was over $300, the shop keeps a fee of 10% of the amount paid. \
Take the fee off after rule 4.
7. A faulty item gets back the full amount paid if it is sent back within 365 days of delivery. \
Rules 1 to 6 do not apply to it.
8. A discount code is shared by every item in the order in proportion to price, including the \
items the customer keeps. The amount paid for an item is its price minus its share.
9. A return label costs $8 for each parcel and comes off the total. Members do not pay for it, and \
neither does anyone who sends back a faulty item that qualifies under rule 7.
10. A refund is never below $0."""

HOLIDAY_START, HOLIDAY_END, HOLIDAY_LIMIT = (11, 1), (12, 24), (1, 31)
WINDOW, MEMBER_WINDOW, FAULT_WINDOW = 30, 60, 365
FEE_THRESHOLD, LABEL = 300, 8
SAFETY_GEAR = ("climbing rope", "climbing helmet")
EVERYDAY = (
    "rain jacket",
    "trail boots",
    "fleece",
    "backpack",
    "camping stove",
    "trekking poles",
    "sleeping mat",
    "headlamp",
)
BIG_TICKET = ("four-person tent", "down sleeping bag", "expedition parka", "touring paddle")


@dataclass(frozen=True)
class Item:
    """One thing in the order."""

    name: str
    price: int
    used: bool = False
    faulty: bool = False
    kept: bool = False


@dataclass(frozen=True)
class Parcel:
    """One return, with everything the rules ask about."""

    delivered: date
    sent_back: date
    member: bool
    items: tuple[Item, ...]
    code_percent: int = 0

    @property
    def code_value(self) -> int:
        """Dollars taken off the whole order."""
        return sum(item.price for item in self.items) * self.code_percent // 100


def last_day(parcel: Parcel) -> date:
    """The last day on which items without a fault can be sent back (rules 1 and 2)."""
    limit = parcel.delivered + timedelta(days=MEMBER_WINDOW if parcel.member else WINDOW)
    if HOLIDAY_START <= (parcel.delivered.month, parcel.delivered.day) <= HOLIDAY_END:
        return max(limit, date(parcel.delivered.year + 1, *HOLIDAY_LIMIT))
    return limit


def refund_due(parcel: Parcel) -> int:
    """The answer key: what the rulebook says this parcel is worth, in whole dollars."""
    in_time = parcel.sent_back <= last_day(parcel)
    fault_in_time = parcel.sent_back <= parcel.delivered + timedelta(days=FAULT_WINDOW)
    total, label = 0.0, 0 if parcel.member else LABEL
    for item in parcel.items:
        if item.kept:
            continue
        paid = item.price * (100 - parcel.code_percent) / 100
        if item.faulty and fault_in_time:
            total, label = total + paid, 0
        elif in_time and not (item.used and item.name in SAFETY_GEAR):
            fee = 0.1 * paid if paid > FEE_THRESHOLD else 0.0
            total += (paid / 2 if item.used else paid) - fee
    due = max(total - label, 0.0)
    if abs(due - round(due)) > 1e-9:
        raise ValueError(f"not a whole amount: {due}")
    return round(due)


def day_text(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def describe(parcel: Parcel) -> str:
    """The parcel as the refund desk sees it."""

    def label(item: Item) -> str:
        state = "faulty" if item.faulty else "used" if item.used else "unused"
        return f"{item.name}, ${item.price}, {state}"

    back = "; ".join(label(item) for item in parcel.items if not item.kept)
    kept = "; ".join(f"{item.name}, ${item.price}" for item in parcel.items if item.kept)
    parts = [
        f"Delivered {day_text(parcel.delivered)}, sent back {day_text(parcel.sent_back)}.",
        "Member." if parcel.member else "Not a member.",
        f"Sends back: {back}.",
        f"Keeps: {kept}." if kept else "",
        f"Used a ${parcel.code_value} discount code on the order." if parcel.code_percent else "",
    ]
    return " ".join(part for part in parts if part)


# Each kind of parcel is built around one rule that is easy to get wrong.

Builder = Callable[[np.random.Generator], Parcel]


def ordinary_day(rng: np.random.Generator) -> date:
    """A delivery day outside the holiday rule."""
    return date(2026, 1, 5) + timedelta(days=int(rng.integers(0, 260)))


def holiday_day(rng: np.random.Generator) -> date:
    """A delivery day inside the holiday rule."""
    return date(2025, 11, 3) + timedelta(days=int(rng.integers(0, 50)))


def everyday_item(rng: np.random.Generator, *, used: bool | None = None) -> Item:
    price = int(rng.integers(3, 14)) * 20
    worn = bool(rng.integers(2)) if used is None else used
    return Item(str(rng.choice(EVERYDAY)), price, used=worn)


def big_item(rng: np.random.Generator, *, used: bool) -> Item:
    return Item(str(rng.choice(BIG_TICKET)), int(rng.integers(4, 8)) * 100, used=used)


def after(delivered: date, days: int, member: bool, *items: Item, code: int = 0) -> Parcel:
    return Parcel(delivered, delivered + timedelta(days=days), member, items, code)


def last_day_or_late(rng: np.random.Generator) -> Parcel:
    days = int(rng.choice([29, 30, 31, 32]))
    return after(ordinary_day(rng), days, False, everyday_item(rng))


def member_window(rng: np.random.Generator) -> Parcel:
    days = int(rng.integers(35, 60)) if rng.random() < 0.7 else int(rng.integers(61, 80))
    return after(ordinary_day(rng), days, True, everyday_item(rng))


def holiday_window(rng: np.random.Generator) -> Parcel:
    delivered = holiday_day(rng)
    back = date(2026, 1, 31) + timedelta(days=int(rng.choice([-12, -4, 0, 3, 9])))
    return Parcel(delivered, back, bool(rng.integers(2)), (everyday_item(rng),))


def safety_gear(rng: np.random.Generator) -> Parcel:
    gear = Item(
        str(rng.choice(SAFETY_GEAR)), int(rng.integers(4, 14)) * 20, used=rng.random() < 0.7
    )
    return after(ordinary_day(rng), int(rng.integers(3, 28)), False, gear, everyday_item(rng))


def big_ticket(rng: np.random.Generator) -> Parcel:
    days = int(rng.integers(3, 28))
    return after(ordinary_day(rng), days, False, big_item(rng, used=rng.random() < 0.7))


def late_fault(rng: np.random.Generator) -> Parcel:
    days = int(rng.choice([95, 180, 300, 364, 367, 390]))
    return after(ordinary_day(rng), days, False, replace(everyday_item(rng), faulty=True))


def shared_code(rng: np.random.Generator) -> Parcel:
    kept = replace(everyday_item(rng, used=False), kept=True)
    code = int(rng.choice([10, 20]))
    days = int(rng.integers(3, 28))
    return after(ordinary_day(rng), days, False, everyday_item(rng), kept, code=code)


def fault_and_change_of_mind(rng: np.random.Generator) -> Parcel:
    broken = replace(everyday_item(rng), faulty=True)
    days = int(rng.choice([12, 25, 40, 75]))
    return after(ordinary_day(rng), days, False, broken, everyday_item(rng))


def code_on_big_ticket(rng: np.random.Generator) -> Parcel:
    kept = replace(everyday_item(rng, used=False), kept=True)
    code = int(rng.choice([10, 20]))
    days = int(rng.integers(3, 28))
    return after(ordinary_day(rng), days, False, big_item(rng, used=True), kept, code=code)


KINDS: dict[str, Builder] = {
    builder.__name__: builder
    for builder in (
        last_day_or_late,
        member_window,
        holiday_window,
        safety_gear,
        big_ticket,
        late_fault,
        shared_code,
        fault_and_change_of_mind,
        code_on_big_ticket,
    )
}


def pad(rng: np.random.Generator, parcel: Parcel, extra: int) -> Parcel:
    """Make a parcel harder by adding ordinary items and, above one, a discount code."""
    items = list(parcel.items)
    items += [everyday_item(rng) for _ in range(extra)]
    if extra > 1:
        items.append(replace(everyday_item(rng, used=False), kept=True))
        parcel = replace(parcel, code_percent=parcel.code_percent or int(rng.choice([10, 20])))
    return replace(parcel, items=tuple(items))


def draw_shift(rng: np.random.Generator, shift_id: str, *, extra: int) -> Pile:
    """Draw one agent's workload: one parcel of every kind, in random order."""
    names = list(KINDS)
    tickets = []
    for number, index in enumerate(rng.permutation(len(names)), start=1):
        parcel = pad(rng, KINDS[names[index]](rng), extra)
        answer = str(refund_due(parcel))
        tickets.append(Ticket(f"{shift_id}-{number}", describe(parcel), names[index], answer))
    return Pile(tuple(tickets))


def write_brief(pile: Pile, arm: Arm) -> str:
    """The prompt. Both versions of the agent read the same words."""
    del arm
    parcels = "\n".join(f"{ticket.ticket_id}: {ticket.text}" for ticket in pile.tickets)
    return (
        "You work the refund desk at Harbor & Pine, an outdoor-gear shop. Work out how much to pay "
        "back for every parcel.\n\n"
        f"## Refund rules\n{RULEBOOK}\n\n"
        f"{notebook_section()}"
        f"## Parcels\n{parcels}\n\n"
        "## Your answer\nReply with JSON only, in this form:\n"
        '{"decisions": {"<parcel id>": <dollars>}, "notes": ["<line>"]}\n'
        f"Give one amount in whole dollars for every parcel. {notes_request()}"
    )


def clean_amount(decision: str) -> str:
    """A dollar amount in the form of the answer key: "$1,152.00" becomes "1152"."""
    text = re.sub(r"[$,\s]", "", decision)
    if not re.fullmatch(r"-?\d+(\.\d+)?", text):
        raise UnreadableAnswerError(f"not an amount: {decision}")
    amount = float(text)
    return str(round(amount)) if amount.is_integer() else str(amount)


def refund_desk(extra: int) -> Job:
    """The refund desk at one level of difficulty: how many ordinary items pad each parcel."""
    return Job(
        name=f"refunds-{extra}",
        draw=partial(draw_shift, extra=extra),
        brief=write_brief,
        clean=clean_amount,
    )
