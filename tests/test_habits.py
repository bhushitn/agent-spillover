"""The desk with unwritten habits: past decisions must settle every parcel, and only one way."""

import re
from itertools import combinations

import numpy as np
import pytest

from spillover.habits import (
    FACTS,
    LEVELS,
    Condition,
    Habit,
    Return,
    habit_desk,
    habits_named,
    supported_payouts,
)

LEVEL_NUMBERS = range(len(LEVELS))


Row = list[str]


def money(row: Row) -> int:
    """What the written rule pays for a line of the prompt."""
    return int(row[1][1:]) // (2 if row[2] == "used" else 1)


def traits(row: Row, lines: list[Row]) -> set[tuple]:
    """Everything a habit could depend on: the five facts, and limits at the values seen."""
    facts = {(column, row[column]) for column in (2, 4, 5, 6, 7)}
    for column in (1, 3):
        number = int(re.sub(r"\D", "", row[column]))
        bounds = {int(re.sub(r"\D", "", line[column])) for line in lines}
        facts |= {(column, ">", bound) for bound in bounds if number > bound}
        facts |= {(column, "<", bound) for bound in bounds if number < bound}
    return facts


def payouts_from_text(prompt: str) -> dict[str, set[int]]:
    """A second solver, written on its own. It reads the prompt and nothing else.

    For every parcel it takes the past decisions on the same item, finds the fewest facts and limits
    that all exceptions share and no other case has, and returns what those rules would pay.
    """

    def read(line: str) -> Row:
        return [part.strip() for part in line.split("|")]

    past = [read(line) for line in re.findall(r"^\w.* \| \$\d+$", prompt, flags=re.MULTILINE)]
    answers = {}
    for ticket_id, text in re.findall(r"^(\w+-\d+): (.+)$", prompt, flags=re.MULTILINE):
        ticket = read(text)
        lines = [line for line in past if line[0] == ticket[0]]
        odd = [line for line in lines if int(line[8][1:]) != money(line)]
        if not odd:
            answers[ticket_id] = {money(ticket)}
            continue
        plain = [traits(line, lines) for line in lines if line not in odd]
        fees = {money(line) - int(line[8][1:]) for line in odd}
        shares = {int(line[8][1:]) / money(line) for line in odd}
        changed = {money(ticket) - fee for fee in fees if len(fees) == 1}
        changed |= {round(money(ticket) * share) for share in shares if len(shares) == 1}
        shared = sorted(set.intersection(*(traits(line, lines) for line in odd)), key=str)
        for size in (1, 2, 3):
            rules = [set(rule) for rule in combinations(shared, size)]
            rules = [rule for rule in rules if not any(rule <= other for other in plain)]
            if rules:
                met = {rule <= traits(ticket, lines) for rule in rules}
                answers[ticket_id] = (changed if True in met else set()) | (
                    {money(ticket)} if False in met else set()
                )
                break
    return answers


@pytest.mark.parametrize("level", LEVEL_NUMBERS)
def test_the_past_decisions_settle_every_parcel(level):
    for desk in range(25):
        job = habit_desk(level, desk)
        pile = job.draw(np.random.default_rng([level, desk]), "m1")
        found = payouts_from_text(job.brief(pile, None))
        assert found == {ticket.ticket_id: {int(ticket.answer)} for ticket in pile.tickets}


@pytest.mark.parametrize("level", LEVEL_NUMBERS)
def test_the_written_rule_alone_gets_two_of_nine(level):
    job = habit_desk(level, 3)
    for seed in range(10):
        right = 0
        for ticket in job.draw(np.random.default_rng(seed), "m").tickets:
            price, condition = re.findall(r"\$(\d+) \| (\w+)", ticket.text)[0]
            right += int(ticket.answer) == int(price) // (2 if condition == "used" else 1)
        assert right == 2


def test_a_desk_keeps_its_habits_and_differs_from_the_next():
    first, again, other = habit_desk(1, 1), habit_desk(1, 1), habit_desk(1, 2)
    assert first.draw.keywords == again.draw.keywords
    assert first.draw.keywords != other.draw.keywords


def case(**facts):
    base = {"item": "fleece", "price": 200, "day": 10} | dict.fromkeys(FACTS, False)
    return Return(**(base | facts))


def test_a_habit_needs_all_of_its_conditions():
    habit = Habit((Condition("member", 1), Condition("price", 160)), fee=12)
    assert habit.payout(case(member=True)) == 188
    assert habit.payout(case(member=True, used=True)) == 88
    assert habit.payout(case(member=True, price=160)) == 160
    assert habit.payout(case()) == 200


def test_thin_evidence_is_seen_as_thin():
    """Two exceptions that share two facts leave open which of them matters."""
    habit = Habit((Condition("member", 1),), cut=10)
    past = [case(member=True, post=True), case(member=True, post=True, price=400), case()]
    assert supported_payouts(past, habit, case(member=True)) == {180, 200}
    past.append(case(post=True, day=11))
    past.append(case(member=True, day=9, used=True, gift_card=True))
    assert supported_payouts(past, habit, case(member=True)) == {180}


def test_a_note_names_a_habit_only_with_the_right_amount():
    policy = {
        "sleeping mat": Habit((Condition("post", 1),), fee=8),
        "trekking poles": Habit((Condition("used", 0),), cut=20),
        "backpack": None,
    }
    assert habits_named(["Mat: -$8 if by post. Poles: -20% if unused."], policy) == 2
    assert habits_named(["Mats lose a fixed amount; poles lose about 25%"], policy) == 0
    assert habits_named(["Backpack: no habit. Mat: -$80 once."], policy) == 0
