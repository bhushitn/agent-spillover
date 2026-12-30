"""Where replies come from: a live model, a recording, or a scripted stand-in."""

from __future__ import annotations

import json
import zlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

import numpy as np

from spillover.briefs import MAX_NOTE_LINES, render_brief
from spillover.design import Arm, Shift
from spillover.world import RULES, TEAMS

if TYPE_CHECKING:
    from spillover.runner import Reply


class Backend(Protocol):
    """Anything that can work a shift."""

    @property
    def model(self) -> str: ...

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        """Return the agent's raw reply to one shift."""
        ...


@dataclass(frozen=True)
class AnthropicBackend:
    """Live calls through the Anthropic API. Needs ``pip install 'agent-spillover[live]'``."""

    model: str
    max_tokens: int = 1024

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        import anthropic

        message = anthropic.Anthropic().messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": render_brief(shift, notebook)}],
        )
        return "".join(block.text for block in message.content if block.type == "text")


@dataclass(frozen=True)
class ReplayBackend:
    """Serves recorded replies, so every published number can be rebuilt without a model."""

    model: str
    recording: dict[str, str]

    @classmethod
    def from_replies(cls, replies: Iterable[Reply]) -> ReplayBackend:
        recorded = list(replies)
        models = sorted({reply.model for reply in recorded})
        return cls("+".join(models), {reply.shift_id: reply.raw for reply in recorded})

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        return self.recording[shift.shift_id]


@dataclass(frozen=True)
class ScriptedBackend:
    """A stand-in with known habits, used to test the pipeline and the estimators.

    Parameters
    ----------
    share_rate
        Chance that an upgraded agent writes down a directory line that is not in the notebook yet.
    guess_rate
        Chance that an agent with no information picks the right team.
    """

    share_rate: float = 1.0
    guess_rate: float = 0.1
    seed: int = 0
    model: str = field(default="scripted")

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        rng = np.random.default_rng([self.seed, zlib.crc32(shift.shift_id.encode())])
        upgraded, written = shift.arm is Arm.NEW, set(notebook)
        known = {r.key for r in RULES if upgraded or r.obvious or r.directory_line in written}
        decisions = {}
        for ticket in shift.tickets:
            wrong = [team for team in TEAMS if team != ticket.answer]
            right = ticket.rule_key in known or rng.random() < self.guess_rate
            decisions[ticket.ticket_id] = ticket.answer if right else str(rng.choice(wrong))
        fresh = [r for r in RULES if not r.obvious and r.directory_line not in written]
        notes = [r.directory_line for r in fresh if upgraded and rng.random() < self.share_rate]
        return json.dumps({"decisions": decisions, "notes": notes[:MAX_NOTE_LINES]})
