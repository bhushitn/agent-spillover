"""The two studies: which job, which teams, and which model works each shift."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from spillover.design import Plan, Shift, make_plan
from spillover.habits import LEVELS, habit_desk
from spillover.job import Arm, Job, Pile, Ticket
from spillover.refunds import refund_desk
from spillover.routing import ROUTING

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-6"


@dataclass(frozen=True)
class Study:
    """Everything that is fixed before the first call.

    Attributes
    ----------
    number
        1 or 2. Names the data and output folders.
    upgrade
        What the new version of the agent has that the old one lacks.
    job_for
        The job of a team. Every team of Study 1 has the same one. In Study 2 each team works at a
        desk with habits of its own.
    model_for
        The model that works a shift. It depends on the team in Study 1 and on the arm in Study 2.
    effort
        How long the model may think. ``None`` leaves the platform's own setting.
    """

    number: int
    upgrade: str
    job_for: Callable[[int], Job]
    teams: tuple[int, ...]
    seed: int
    model_for: Callable[[Shift], str]
    effort: str | None = None

    def plan(self, team: int) -> Plan:
        """One team's schedule."""
        return make_plan(team, self.job_for(team), self.seed)

    def plans(self) -> list[Plan]:
        return [self.plan(team) for team in self.teams]


STUDY_1 = Study(
    number=1,
    upgrade="access to the company directory",
    job_for=lambda team: ROUTING,
    teams=tuple(range(1, 7)),
    seed=20261230,
    model_for=lambda shift: HAIKU if shift.team <= 3 else SONNET,
)

# Picked by the rule in ``difficulty`` from the second check: a habit depends on two facts.
LEVEL = 1


def study_2(level: int = LEVEL) -> Study:
    """Study 2, by default at the level it ran at."""
    return Study(
        number=2,
        upgrade="a better model",
        job_for=lambda team: habit_desk(level, desk_seed=team),
        teams=tuple(range(1, 13)),
        seed=20261231,
        model_for=lambda shift: SONNET if shift.arm is Arm.NEW else HAIKU,
        effort="low",
    )


@dataclass(frozen=True)
class CheckShift:
    """One call of a difficulty check: one model, one pile, an empty notebook."""

    check: int
    level: int
    number: int
    model: str
    job: Job
    pile: Pile

    @property
    def tickets(self) -> tuple[Ticket, ...]:
        return self.pile.tickets

    @property
    def arm(self) -> str:
        return "new" if self.model == SONNET else "old"

    @property
    def shift_id(self) -> str:
        name = "check" if self.check == 1 else f"check{self.check}"
        return f"{name}-{self.level}-{self.number}-{self.arm}"


def difficulty_check(check: int) -> list[CheckShift]:
    """Both models work the same piles at every level. No pile is used again in the study.

    The first check used the desk with printed rules: three levels with four piles each. The second
    uses the desk with unwritten habits: four levels with two piles each, every pile from a desk of
    its own.
    """
    levels, piles = (3, 4) if check == 1 else (len(LEVELS), 2)
    seed, prefix = (4117, "c") if check == 1 else (4118, "d")
    return [
        CheckShift(check, level, number, model, job, pile)
        for level in range(levels)
        for number in range(1, piles + 1)
        for job in [refund_desk(level) if check == 1 else habit_desk(level, 1000 + number)]
        for pile in [
            job.draw(np.random.default_rng([seed, level, number]), f"{prefix}{level}{number}")
        ]
        for model in (HAIKU, SONNET)
    ]
