"""Run a team through its week, one day at a time.

The only state that survives from one day to the next is what agents wrote in their notebooks. We
rebuild it from the log of raw replies every time, so a run can stop, resume or be replayed from the
log and always lands in the same place.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from spillover.backends import Backend
from spillover.briefs import Answer, parse_answer, render_brief
from spillover.design import Plan, Shift


@dataclass(frozen=True)
class Reply:
    """One raw reply, exactly as the agent wrote it."""

    model: str
    shift_id: str
    raw: str


def answers_for(plan: Plan, replies: Iterable[Reply]) -> dict[str, Answer]:
    """Parse the replies that belong to this plan, keyed by shift."""
    shifts = {shift.shift_id: shift for shift in plan.shifts}
    return {
        reply.shift_id: parse_answer(reply.raw, shifts[reply.shift_id])
        for reply in replies
        if reply.shift_id in shifts
    }


def notebooks_before(plan: Plan, day: int, answers: Mapping[str, Answer]) -> dict[str, list[str]]:
    """What each notebook says on the morning of ``day``: every line from earlier days, in order."""
    notebooks: dict[str, list[str]] = defaultdict(list)
    for earlier in range(1, day):
        for shift in plan.on_day(earlier):
            notebooks[shift.notebook].extend(answers[shift.shift_id].notes)
    return dict(notebooks)


def next_shifts(plan: Plan, replies: Iterable[Reply]) -> list[tuple[Shift, list[str]]]:
    """The shifts that can start now, each with the notebook it should read.

    Returns an empty list when the week is over. A day opens only once every shift of the day before
    has a reply.
    """
    answers = answers_for(plan, replies)
    for day in range(1, plan.days + 1):
        waiting = [shift for shift in plan.on_day(day) if shift.shift_id not in answers]
        if waiting:
            notebooks = notebooks_before(plan, day, answers)
            return [(shift, notebooks.get(shift.notebook, [])) for shift in waiting]
    return []


def run_plan(plan: Plan, backend: Backend, workers: int = 8) -> list[Reply]:
    """Play a whole week. Shifts of one day run in parallel, days run in order.

    Two shifts of the same team that put the same prompt to the same version of the agent share one
    reply. Worlds therefore start from the same first day and can only drift apart through what is
    in their notebooks.
    """
    replies: list[Reply] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while batch := next_shifts(plan, replies):
            keys = [(shift.arm, render_brief(shift, lines)) for shift, lines in batch]
            unique = dict(zip(keys, batch, strict=True))
            raws = pool.map(lambda item: backend.reply(*item), unique.values())
            raw_for = dict(zip(unique, raws, strict=True))
            replies.extend(
                Reply(backend.model_for(shift), shift.shift_id, raw_for[key])
                for key, (shift, _) in zip(keys, batch, strict=True)
            )
    return replies


def save_replies(replies: Iterable[Reply], path: Path) -> None:
    """Append replies to a JSON Lines log."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as log:
        for reply in replies:
            log.write(json.dumps(asdict(reply), ensure_ascii=False) + "\n")


def load_replies(path: Path) -> list[Reply]:
    """Read a log written by :func:`save_replies`. A missing file is an empty log."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as log:
        return [Reply(**json.loads(line)) for line in log if line.strip()]
