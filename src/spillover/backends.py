"""Where replies come from: a live model, a recording, or a scripted stand-in."""

from __future__ import annotations

import json
import zlib
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

import numpy as np

from spillover.briefs import render_brief
from spillover.design import Shift
from spillover.job import MAX_NOTE_LINES, Arm
from spillover.routing import RULES, TEAMS

if TYPE_CHECKING:
    from spillover.runner import Reply


class Backend(Protocol):
    """Anything that can work a shift."""

    def model_for(self, shift: Shift) -> str:
        """The name of the model that works this shift."""
        ...

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        """Return the agent's raw reply to one shift."""
        ...


@dataclass(frozen=True)
class AnthropicBackend:
    """Live calls through the Anthropic API. Needs ``pip install 'agent-spillover[live]'``."""

    choose_model: Callable[[Shift], str]
    effort: str | None = None
    max_tokens: int = 4096

    def model_for(self, shift: Shift) -> str:
        return self.choose_model(shift)

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        import anthropic

        extra: dict[str, Any] = {"output_config": {"effort": self.effort}} if self.effort else {}
        message = anthropic.Anthropic().messages.create(
            model=self.model_for(shift),
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": render_brief(shift, notebook)}],
            extra_body=extra,
        )
        return "".join(block.text for block in message.content if block.type == "text")


@dataclass(frozen=True)
class ReplayBackend:
    """Serves recorded replies, so every published number can be rebuilt without a model."""

    recording: dict[str, Reply]

    @classmethod
    def from_replies(cls, replies: Iterable[Reply]) -> ReplayBackend:
        return cls({reply.shift_id: reply for reply in replies})

    def model_for(self, shift: Shift) -> str:
        return self.recording[shift.shift_id].model

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        return self.recording[shift.shift_id].raw


def shift_rng(seed: int, shift: Shift) -> np.random.Generator:
    """Randomness that belongs to one shift, whatever order shifts run in."""
    return np.random.default_rng([seed, zlib.crc32(shift.shift_id.encode())])


@dataclass(frozen=True)
class ScriptedRouter:
    """Study 1's stand-in, with habits we know, for testing the pipeline and the estimators.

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

    def model_for(self, shift: Shift) -> str:
        return "scripted"

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        rng = shift_rng(self.seed, shift)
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


@dataclass(frozen=True)
class ScriptedClerk:
    """Study 2's stand-in: two levels of skill, and tips that may or may not help.

    Parameters
    ----------
    old_skill, new_skill
        Chance that each version gets a parcel right on its own.
    tip_value
        Share of the gap between them that a tip about the right kind of parcel closes.
    """

    old_skill: float = 0.6
    new_skill: float = 0.9
    tip_value: float = 0.0
    seed: int = 0

    def model_for(self, shift: Shift) -> str:
        return f"scripted-{shift.arm}"

    def reply(self, shift: Shift, notebook: Sequence[str]) -> str:
        rng = shift_rng(self.seed, shift)
        gap = self.new_skill - self.old_skill
        decisions, tips = {}, []
        for ticket in shift.tickets:
            tip = f"watch out for {ticket.rule_key}"
            skill = self.new_skill if shift.arm is Arm.NEW else self.old_skill
            if shift.arm is Arm.OLD and tip in notebook:
                skill += self.tip_value * gap
            right = rng.random() < skill
            decisions[ticket.ticket_id] = int(ticket.answer) + (0 if right else 1)
            if shift.arm is Arm.NEW and tip not in notebook:
                tips.append(tip)
        return json.dumps({"decisions": decisions, "notes": tips[:MAX_NOTE_LINES]})
