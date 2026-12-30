"""Study 2's difficulty check: score both models at every level, then pick one by a fixed rule.

The rule is in ``protocols/study2.md`` and was committed before the first call of the check.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from spillover.briefs import read_reply
from spillover.refunds import refund_desk
from spillover.runner import Reply
from spillover.studies import difficulty_check

NEW_AT_LEAST, OLD_AT_LEAST, GAP_AT_LEAST = 75.0, 25.0, 15.0


def difficulty_table(replies: Iterable[Reply]) -> pd.DataFrame:
    """Percent of parcels right, one row per level, with the gap between the models."""
    raw = {reply.shift_id: reply.raw for reply in replies}
    rows = [
        {
            "extra": shift.extra,
            "arm": shift.arm,
            "correct": answer.decisions[ticket.ticket_id] == ticket.answer,
        }
        for shift in difficulty_check()
        if shift.shift_id in raw
        for answer in [read_reply(raw[shift.shift_id], shift.tickets, refund_desk(shift.extra))]
        for ticket in shift.tickets
    ]
    table = pd.DataFrame(rows).groupby(["extra", "arm"])["correct"].mean().mul(100).unstack()
    # Rounding keeps two equal gaps equal, so that a tie is seen as one.
    return table.assign(gap=table["new"] - table["old"])[["old", "new", "gap"]].round(6)


def choose_difficulty(table: pd.DataFrame) -> int | None:
    """The level with the largest gap among those that qualify. ``None`` if none does."""
    fits = table[
        (table["new"] >= NEW_AT_LEAST)
        & (table["old"] >= OLD_AT_LEAST)
        & (table["gap"] >= GAP_AT_LEAST)
    ]
    # idxmax returns the first maximum, and levels are sorted, so a tie goes to the easier one.
    return None if fits.empty else int(fits.sort_index()["gap"].idxmax())
