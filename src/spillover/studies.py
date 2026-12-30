"""The two studies: which job, which teams, and which model works each shift."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

import numpy as np

from spillover.design import Plan, Shift, make_plan
from spillover.job import Arm, Job, Ticket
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
    model_for
        The model that works a shift. It depends on the team in Study 1 and on the arm in Study 2.
    effort
        How long the model may think. ``None`` leaves the platform's own setting.
    """

    number: int
    upgrade: str
    job: Job
    teams: tuple[int, ...]
    seed: int
    model_for: Callable[[Shift], str]
    effort: str | None = None

    def plan(self, team: int) -> Plan:
        """One team's schedule."""
        return make_plan(team, self.job, self.seed)

    def plans(self) -> list[Plan]:
        return [self.plan(team) for team in self.teams]


STUDY_1 = Study(
    number=1,
    upgrade="access to the company directory",
    job=ROUTING,
    teams=tuple(range(1, 7)),
    seed=20261230,
    model_for=lambda shift: HAIKU if shift.team <= 3 else SONNET,
)

# How hard Study 2's parcels are gets settled by the difficulty check, before any team is run.
DIFFICULTIES = (0, 1, 2)
CHECK_PILES = 4
CHECK_SEED = 4117


def study_2(extra: int) -> Study:
    """Study 2 at one level of difficulty."""
    return Study(
        number=2,
        upgrade="a better model",
        job=refund_desk(extra),
        teams=tuple(range(1, 13)),
        seed=20261231,
        model_for=lambda shift: SONNET if shift.arm is Arm.NEW else HAIKU,
        effort="low",
    )


@dataclass(frozen=True)
class CheckShift:
    """One call of the difficulty check: one model, one pile of parcels, an empty notebook."""

    extra: int
    pile: int
    model: str
    tickets: tuple[Ticket, ...]

    @property
    def arm(self) -> str:
        return "new" if self.model == SONNET else "old"

    @property
    def shift_id(self) -> str:
        return f"check-{self.extra}-{self.pile}-{self.arm}"


def difficulty_check(
    difficulties: Iterable[int] = DIFFICULTIES, piles: int = CHECK_PILES
) -> list[CheckShift]:
    """Both models work the same piles at every difficulty. The piles are not used again."""
    return [
        CheckShift(extra, pile, model, tickets)
        for extra in difficulties
        for pile in range(1, piles + 1)
        for tickets in [
            refund_desk(extra).draw(
                np.random.default_rng([CHECK_SEED, extra, pile]), f"c{extra}{pile}"
            )
        ]
        for model in (HAIKU, SONNET)
    ]
