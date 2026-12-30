"""What an agent reads, and how we read what it writes.

The brief never mentions an experiment, a second version of the agent, or a comparison. Writing in
the notebook is offered and never required, because how much agents share when nobody insists is one
of the things we want to learn.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from spillover.design import Arm, Shift
from spillover.world import TEAMS, directory_text

MAX_NOTE_LINES = 3
EMPTY_NOTEBOOK = "(empty)"
NOTEBOOK_SLOT = "{{NOTEBOOK}}"


class UnreadableAnswerError(ValueError):
    """The agent replied, but not in a form we can score."""


@dataclass(frozen=True)
class Answer:
    """One agent's routing decisions, plus whatever it chose to leave behind."""

    decisions: dict[str, str]
    notes: tuple[str, ...] = ()


def brief_template(shift: Shift) -> str:
    """The brief for one shift, with a slot where the notebook goes.

    Keeping the slot separate lets any runner, in Python or in a browser, fill in the notebook and
    end up with exactly the same prompt.
    """
    directory = f"## Internal directory\n{directory_text()}\n\n" if shift.arm is Arm.NEW else ""
    tickets = "\n".join(f"{ticket.ticket_id}: {ticket.text}" for ticket in shift.tickets)
    return (
        "You work the front desk at Harbor & Pine, an outdoor-gear shop. Every customer message "
        "goes to one team. Decide which.\n\n"
        f"## Teams\n{', '.join(TEAMS)}\n\n"
        f"{directory}"
        "## Desk notebook\nEveryone on this desk reads it before they start.\n"
        f"{NOTEBOOK_SLOT}\n\n"
        f"## Messages\n{tickets}\n\n"
        "## Your answer\nReply with JSON only, in this form:\n"
        '{"decisions": {"<message id>": "<team>"}, "notes": ["<line>"]}\n'
        "Give one team for every message. If you are not sure, give your best guess. `notes` can "
        f"hold up to {MAX_NOTE_LINES} short lines for the desk notebook that would help whoever "
        "works here next. Leave it empty if nothing is worth saving.\n"
    )


def notebook_text(lines: Sequence[str]) -> str:
    """The notebook as it appears in the brief."""
    return "\n".join(f"- {line}" for line in lines) or EMPTY_NOTEBOOK


def render_brief(shift: Shift, notebook: Sequence[str]) -> str:
    """The full prompt for one shift."""
    return brief_template(shift).replace(NOTEBOOK_SLOT, notebook_text(notebook))


def parse_answer(raw: str, shift: Shift) -> Answer:
    """Read an agent's JSON reply and check it against the shift.

    Raises
    ------
    UnreadableAnswerError
        If there is no JSON object, a message has no decision, or a team does not exist.
    """
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if match is None:
        raise UnreadableAnswerError("no JSON object in the reply")
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError as error:
        raise UnreadableAnswerError(f"invalid JSON: {error}") from error

    given = {str(k): str(v).strip() for k, v in payload.get("decisions", {}).items()}
    missing = [t.ticket_id for t in shift.tickets if t.ticket_id not in given]
    if missing:
        raise UnreadableAnswerError(f"no decision for {', '.join(missing)}")
    unknown = sorted(set(given.values()) - set(TEAMS))
    if unknown:
        raise UnreadableAnswerError(f"unknown team {', '.join(unknown)}")

    lines = (" ".join(str(line).split()) for line in payload.get("notes") or [])
    return Answer(
        decisions={t.ticket_id: given[t.ticket_id] for t in shift.tickets},
        notes=tuple(line for line in lines if line)[:MAX_NOTE_LINES],
    )
