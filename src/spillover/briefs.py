"""What an agent reads, and how we read what it writes.

A brief never mentions an experiment, a second version of the agent, or a comparison. Writing in
the notebook is offered and never required, because how much agents share when nobody insists is one
of the things we want to learn.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from spillover.design import Shift
from spillover.job import MAX_NOTE_LINES, NOTEBOOK_SLOT, Job, Ticket, UnreadableAnswerError

EMPTY_NOTEBOOK = "(empty)"


@dataclass(frozen=True)
class Answer:
    """One agent's decisions, plus whatever it chose to leave behind."""

    decisions: dict[str, str]
    notes: tuple[str, ...] = ()


def brief_template(shift: Shift) -> str:
    """The brief for one shift, with a slot where the notebook goes."""
    return shift.job.brief(shift.tickets, shift.arm)


def notebook_text(lines: Sequence[str]) -> str:
    """The notebook as it appears in the brief."""
    return "\n".join(f"- {line}" for line in lines) or EMPTY_NOTEBOOK


def render_brief(shift: Shift, notebook: Sequence[str]) -> str:
    """The full prompt for one shift."""
    return brief_template(shift).replace(NOTEBOOK_SLOT, notebook_text(notebook))


def parse_answer(raw: str, shift: Shift) -> Answer:
    """Read the reply to a shift."""
    return read_reply(raw, shift.tickets, shift.job)


def read_reply(raw: str, tickets: Sequence[Ticket], job: Job) -> Answer:
    """Read an agent's JSON reply and check it against the tickets it was given.

    Raises
    ------
    UnreadableAnswerError
        If there is no JSON object, a ticket has no decision, or a decision makes no sense.
    """
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if match is None:
        raise UnreadableAnswerError("no JSON object in the reply")
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError as error:
        raise UnreadableAnswerError(f"invalid JSON: {error}") from error

    given = {str(key): str(value) for key, value in payload.get("decisions", {}).items()}
    missing = [ticket.ticket_id for ticket in tickets if ticket.ticket_id not in given]
    if missing:
        raise UnreadableAnswerError(f"no decision for {', '.join(missing)}")

    lines = (" ".join(str(line).split()) for line in payload.get("notes") or [])
    return Answer(
        decisions={t.ticket_id: job.clean(given[t.ticket_id]) for t in tickets},
        notes=tuple(line for line in lines if line)[:MAX_NOTE_LINES],
    )
