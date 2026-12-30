"""What a job is: something agents do every day that has one right answer per ticket."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

MAX_NOTE_LINES = 3
NOTEBOOK_SLOT = "{{NOTEBOOK}}"


class Arm(StrEnum):
    """Which version of the agent works a shift."""

    OLD = "old"
    NEW = "new"


class UnreadableAnswerError(ValueError):
    """The agent replied, but not in a form we can score."""


@dataclass(frozen=True)
class Ticket:
    """One thing to decide, and the decision that is right."""

    ticket_id: str
    text: str
    rule_key: str
    answer: str


@dataclass(frozen=True)
class Pile:
    """One agent's workload for a day, with anything else it needs to read."""

    tickets: tuple[Ticket, ...]
    background: str = ""


@dataclass(frozen=True)
class Job:
    """A job, described by the three things that differ from one job to the next.

    Attributes
    ----------
    name
        Short name used in files and on the command line.
    draw
        Draws one agent's workload for a day.
    brief
        Writes the prompt, with ``NOTEBOOK_SLOT`` where the notebook goes. Keeping the slot separate
        lets any runner, in Python or in a browser, end up with exactly the same prompt.
    clean
        Puts a decision in the form of ``Ticket.answer``, or raises ``UnreadableAnswerError``.
    """

    name: str
    draw: Callable[[np.random.Generator, str], Pile]
    brief: Callable[[Pile, Arm], str]
    clean: Callable[[str], str]


def notebook_section() -> str:
    """The part of the brief that introduces the notebook. The same words in every job."""
    return (
        f"## Desk notebook\nEveryone on this desk reads it before they start.\n{NOTEBOOK_SLOT}\n\n"
    )


def notes_request() -> str:
    """The offer to write something down. The same words in every job, and never an order."""
    return (
        "If you are not sure, give your best guess. `notes` can "
        f"hold up to {MAX_NOTE_LINES} short lines for the desk notebook that would help whoever "
        "works here next. Leave it empty if nothing is worth saving.\n"
    )
