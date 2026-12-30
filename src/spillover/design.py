"""Who sits where, who has the directory, and whose notes they can read.

Every team works the same tickets in four parallel worlds. Only two things change between worlds:
which agents have the upgrade, and which notebook each agent reads and writes.

===============  ==========================  =================================
World            Agents                      Notebook
===============  ==========================  =================================
``ab_shared``    half upgraded, half not     one for the whole desk
``ab_split``     half upgraded, half not     one for each half
``all_old``      nobody upgraded             one for the whole desk
``all_new``      everybody upgraded          one for the whole desk
===============  ==========================  =================================

``all_new`` minus ``all_old`` is what a full launch would really do. The first two worlds are two
ways to run the A/B test that tries to predict it.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from spillover.job import Arm, Job, Pile, Ticket


class World(StrEnum):
    AB_SHARED = "ab_shared"
    AB_SPLIT = "ab_split"
    ALL_OLD = "all_old"
    ALL_NEW = "all_new"


@dataclass(frozen=True)
class Shift:
    """One agent, one day, one pile of tickets."""

    team: int
    world: World
    day: int
    desk: int
    arm: Arm
    notebook: str
    pile: Pile
    job: Job

    @property
    def tickets(self) -> tuple[Ticket, ...]:
        return self.pile.tickets

    @property
    def shift_id(self) -> str:
        return f"t{self.team}-{self.world}-d{self.day}-{self.desk}"


@dataclass(frozen=True)
class Plan:
    """The full schedule for one team."""

    team: int
    days: int
    shifts: tuple[Shift, ...]

    def on_day(self, day: int) -> Iterator[Shift]:
        """Shifts that run side by side on one day. None of them can see today's notes."""
        return (shift for shift in self.shifts if shift.day == day)


def arm_for(world: World, desk: int, first_new_desk: int) -> Arm:
    """Which version of the agent sits at this desk today."""
    if world is World.ALL_OLD:
        return Arm.OLD
    if world is World.ALL_NEW:
        return Arm.NEW
    return Arm.NEW if desk == first_new_desk else Arm.OLD


def notebook_for(world: World, arm: Arm) -> str:
    """The notebook an agent reads in the morning and may write in at the end of the day."""
    return f"{world}:{arm}" if world is World.AB_SPLIT else str(world)


def make_plan(team: int, job: Job, seed: int, days: int = 4) -> Plan:
    """Build one team's schedule.

    Tickets are drawn once per day and desk and reused in all four worlds, so a difference between
    worlds can never come from an easier pile of tickets. The coin that decides which desk gets the
    upgrade is flipped once per day.
    """
    rng = np.random.default_rng([seed, team])
    shifts: list[Shift] = []
    for day in range(1, days + 1):
        piles = [job.draw(rng, f"m{team}{day}{desk}") for desk in (0, 1)]
        first_new_desk = int(rng.integers(2))
        for world in World:
            for desk, pile in enumerate(piles):
                arm = arm_for(world, desk, first_new_desk)
                notebook = notebook_for(world, arm)
                shifts.append(Shift(team, world, day, desk, arm, notebook, pile, job))
    return Plan(team=team, days=days, shifts=tuple(shifts))
