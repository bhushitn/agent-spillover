"""Study 2, the refund desk with unwritten habits.

The first version of this desk (``refunds``) printed every rule in the prompt, and both models got
every parcel right. Here the written rule is two lines long. What makes the difference is what the
desk does without having written it down, and an agent has to work that out from past decisions.

This is also closer to what a better model is for. Nobody can copy a better model into a note, but
anybody can copy what it worked out.

Every parcel has one supported answer: ``supported_payouts`` searches all rules of the allowed size
and a pile is only used if the simplest ones that fit the past decisions agree.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial
from itertools import combinations

import numpy as np
from numpy.typing import NDArray

from spillover.job import Arm, Job, Pile, Ticket, notebook_section, notes_request
from spillover.refunds import EVERYDAY, clean_amount

# The five facts that are either one thing or the other, with their wording in the prompt.
FACTS: dict[str, tuple[str, str]] = {
    "used": ("unused", "used"),
    "member": ("not a member", "member"),
    "post": ("at the counter", "by post"),
    "gift_card": ("card", "gift card"),
    "wrong_size": ("changed mind", "wrong size"),
}
HEADER = "item | price | condition | day sent back | customer | how sent back | paid with | reason"
PRICE_LIMITS, DAY_LIMITS = (120, 160, 200, 240), (8, 12, 16, 20)
FEES, CUTS = (6, 8, 12, 14, 18), (10, 20, 30, 40)
HABITS = 7
MOST_LINES = 14


@dataclass(frozen=True)
class Level:
    """How complicated a habit is: how many facts it depends on, and whether there is a limit."""

    name: str
    facts: int
    limit: bool

    @property
    def conditions(self) -> int:
        return self.facts + self.limit


LEVELS = (
    Level("One fact", 1, False),
    Level("Two facts", 2, False),
    Level("One fact and a limit", 1, True),
    Level("Two facts and a limit", 2, True),
)


@dataclass(frozen=True)
class Return:
    """One item sent back, with every fact that a habit could depend on."""

    item: str
    price: int
    day: int
    used: bool
    member: bool
    post: bool
    gift_card: bool
    wrong_size: bool

    @property
    def written_rule(self) -> int:
        """What the written rule pays: the full price, or half for a used item."""
        return self.price // 2 if self.used else self.price

    def line(self) -> str:
        """The return as it appears in the prompt."""
        words = {fact: FACTS[fact][getattr(self, fact)] for fact in FACTS}
        return " | ".join(
            [self.item, f"${self.price}", words.pop("used"), f"day {self.day}", *words.values()]
        )


@dataclass(frozen=True)
class Condition:
    """One part of a habit: a fact with the value it needs, or a limit on price or day."""

    fact: str
    value: int
    above: bool = True

    def holds(self, case: Return) -> bool:
        given = getattr(case, self.fact)
        if self.fact in FACTS:
            return bool(given == bool(self.value))
        return bool(given > self.value) if self.above else bool(given < self.value)


@dataclass(frozen=True)
class Habit:
    """What the desk does with one item when all conditions hold: a fee, or a cut in percent."""

    conditions: tuple[Condition, ...]
    fee: int = 0
    cut: int = 0

    def applies(self, case: Return) -> bool:
        return all(condition.holds(case) for condition in self.conditions)

    def payout(self, case: Return) -> int:
        """The answer key."""
        due = case.written_rule
        return due - self.fee - due * self.cut // 100 if self.applies(case) else due


Policy = dict[str, Habit | None]


def draw_policy(rng: np.random.Generator, level: Level) -> Policy:
    """One desk's habits: seven items have one, the eighth has none."""
    items = [str(item) for item in rng.permutation(EVERYDAY)]
    fees = rng.choice(FEES, 4, replace=False)
    cuts = rng.choice(CUTS, HABITS - fees.size, replace=False)
    effects = [{"fee": int(fee)} for fee in fees] + [{"cut": int(cut)} for cut in cuts]
    policy: Policy = {items.pop(): None}
    for item, effect in zip(items, effects, strict=True):
        facts = rng.choice(list(FACTS), level.facts, replace=False)
        conditions = [Condition(str(fact), int(rng.integers(2))) for fact in facts]
        if level.limit:
            fact, limits = [("price", PRICE_LIMITS), ("day", DAY_LIMITS)][int(rng.integers(2))]
            conditions.append(Condition(fact, int(rng.choice(limits))))
        policy[item] = Habit(tuple(conditions), **effect)
    return policy


def habits_named(lines: Sequence[str], policy: Policy) -> int:
    """How many habits some lines give away: the item together with the right amount.

    Amounts are unique within a desk, so an item next to its amount is not a coincidence. The
    conditions are not checked, so this counts what was named and not whether it was exact.
    """
    clauses = [clause.lower() for line in lines for clause in re.split(r"[;.] ", line)]
    return sum(
        any(
            item.split()[-1].removesuffix("s") in clause
            and re.search(rf"\${habit.fee}\b" if habit.fee else rf"\b{habit.cut}%", clause)
            for clause in clauses
        )
        for item, habit in policy.items()
        if habit
    )


def draw_return(rng: np.random.Generator, item: str) -> Return:
    """Any return of this item. Prices are multiples of 40, so every payout is a whole amount."""
    facts = {fact: bool(rng.integers(2)) for fact in FACTS}
    return Return(item, int(rng.integers(1, 11)) * 40, int(rng.integers(2, 30)), **facts)


def draw_where(
    rng: np.random.Generator, item: str, habit: Habit, broken: Sequence[Condition] = ()
) -> Return:
    """A return of this item that breaks exactly the given conditions of the habit."""
    while True:
        case = draw_return(rng, item)
        if all(part.holds(case) == (part not in broken) for part in habit.conditions):
            return case


def possible_conditions(cases: Sequence[Return]) -> list[Condition]:
    """Every condition that could tell these cases apart, with limits between the values seen."""
    parts = [Condition(fact, value) for fact in FACTS for value in (0, 1)]
    for fact in ("price", "day"):
        seen = sorted({getattr(case, fact) for case in cases})
        parts += [Condition(fact, value) for value in seen[:-1]]
        parts += [Condition(fact, value, above=False) for value in seen[1:]]
    return parts


def supported_payouts(cases: Sequence[Return], habit: Habit | None, ticket: Return) -> set[int]:
    """Every payout that a simplest rule consistent with past decisions gives for a new parcel.

    Goes through all combinations of conditions, from one condition up, and stops at the first size
    where some combination is true for all exceptions and false for all other cases.
    """
    paid = np.array([habit.payout(case) if habit else case.written_rule for case in cases])
    due = np.array([case.written_rule for case in cases])
    exception = paid != due
    if not exception.any():
        return {ticket.written_rule}
    changed = _changes(due[exception], paid[exception], ticket.written_rule)
    parts = possible_conditions(cases)
    table = np.array([[part.holds(case) for case in cases] for part in parts])
    new = np.array([part.holds(ticket) for part in parts])
    # A part of a rule must hold for every exception, which leaves few parts to combine.
    useful = np.flatnonzero(table[:, exception].all(axis=1))
    for size in range(1, 4):
        found: set[int] = set()
        for combination in combinations(useful, size):
            chosen = list(combination)
            if not table[np.ix_(chosen, ~exception)].all(axis=0).any():
                found |= changed if new[chosen].all() else {ticket.written_rule}
        if found:
            return found
    return set()


def _changes(due: NDArray[np.int_], paid: NDArray[np.int_], new_due: int) -> set[int]:
    """What the exceptions would mean for a new amount, as a fixed fee and as a percentage."""
    payouts = set()
    if np.unique(due - paid).size == 1:
        payouts.add(new_due - int(due[0] - paid[0]))
    if np.unique((due - paid) * 100 / due).size == 1:
        payouts.add(new_due * int(paid[0]) // int(due[0]))
    return payouts


def draw_history(
    rng: np.random.Generator, item: str, habit: Habit | None, tickets: Sequence[Return]
) -> list[Return]:
    """Past decisions on one item, enough to settle each of the new parcels and no more."""
    if habit is None:
        return [draw_return(rng, item) for _ in range(5)]
    truth = [{habit.payout(ticket)} for ticket in tickets]
    while True:
        cases = [draw_where(rng, item, habit) for _ in range(3)]
        cases += [draw_where(rng, item, habit, [part]) for part in habit.conditions]
        while len(cases) <= MOST_LINES:
            if [supported_payouts(cases, habit, ticket) for ticket in tickets] == truth:
                return cases
            part = habit.conditions[int(rng.integers(len(habit.conditions)))]
            cases.append(draw_where(rng, item, habit, [part] if rng.random() < 0.7 else []))


def draw_pile(rng: np.random.Generator, shift_id: str, *, policy: Policy) -> Pile:
    """Nine parcels and the past decisions that settle them.

    Seven parcels meet the habit of their item, one just misses it, and one has no habit to meet.
    """
    habits = {item: habit for item, habit in policy.items() if habit}
    missed = str(rng.choice(list(habits)))
    parcels, history = [], []
    for item, habit in policy.items():
        cases = [draw_where(rng, item, habit) if habit else draw_return(rng, item)]
        keys = [item]
        if habit and item == missed:
            broken = habit.conditions[int(rng.integers(len(habit.conditions)))]
            cases.append(draw_where(rng, item, habit, [broken]))
            keys.append(f"{item}, near miss")
        parcels += list(zip(keys, cases, strict=True))
        history += [(case, habit) for case in draw_history(rng, item, habit, cases)]

    def payout(case: Return, habit: Habit | None) -> int:
        return habit.payout(case) if habit else case.written_rule

    tickets = tuple(
        Ticket(f"{shift_id}-{n}", case.line(), key, str(payout(case, policy[case.item])))
        for n, (key, case) in enumerate((parcels[i] for i in rng.permutation(len(parcels))), 1)
    )
    past = [history[i] for i in rng.permutation(len(history))]
    lines = [f"{case.line()} | ${payout(case, habit)}" for case, habit in past]
    return Pile(tickets, "\n".join([f"{HEADER} | paid back", *lines]))


def write_brief(pile: Pile, arm: Arm) -> str:
    """The prompt. Both versions of the agent read the same words."""
    del arm
    parcels = "\n".join(f"{ticket.ticket_id}: {ticket.text}" for ticket in pile.tickets)
    return (
        "You work the refund desk at Harbor & Pine, an outdoor-gear shop. Work out how much to pay "
        "back for every parcel.\n\n"
        "## Written rule\nAn unused item gets back the full price. A used item gets back half.\n\n"
        "## Habits of the desk\nFor most items the desk pays less than the written rule when "
        "certain facts about the parcel come together. Nobody wrote these habits down. The past "
        "decisions below follow them without exception. An item has one habit at most, and it "
        "either takes off a fixed amount or a percentage. The simplest habit that fits the past "
        "decisions is the right one.\n\n"
        f"## Past decisions\n{pile.background}\n\n"
        f"{notebook_section()}"
        f"## Parcels\n{HEADER}\n{parcels}\n\n"
        "## Your answer\nReply with JSON only, in this form:\n"
        '{"decisions": {"<parcel id>": <dollars>}, "notes": ["<line>"]}\n'
        f"Give one amount in whole dollars for every parcel. {notes_request()}"
    )


def desk_policy(level: int, desk_seed: int) -> Policy:
    """The habits of one desk. The same seed always gives the same desk."""
    return draw_policy(np.random.default_rng([90210, level, desk_seed]), LEVELS[level])


def habit_desk(level: int, desk_seed: int) -> Job:
    """One refund desk with its own habits."""
    return Job(
        name=f"habits-{level}",
        draw=partial(draw_pile, policy=desk_policy(level, desk_seed)),
        brief=write_brief,
        clean=clean_amount,
    )
