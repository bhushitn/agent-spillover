"""Study 2's difficulty checks: score both models at every level, then pick one by a fixed rule.

The rule is in ``protocols/study2.md`` and was committed before the first call. The first check
found no level that fits. The second uses the same rule on a different job.

Usage: python -m spillover.difficulty data/study2
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from spillover.briefs import read_reply
from spillover.runner import Reply, load_replies
from spillover.studies import difficulty_check

NEW_AT_LEAST, OLD_AT_LEAST, GAP_AT_LEAST = 75.0, 25.0, 15.0


def difficulty_table(check: int, replies: Iterable[Reply]) -> pd.DataFrame:
    """Percent of parcels right, one row per level, with the gap between the models."""
    raw = {reply.shift_id: reply.raw for reply in replies}
    rows = [
        {
            "level": shift.level,
            "arm": shift.arm,
            "correct": answer.decisions[ticket.ticket_id] == ticket.answer,
        }
        for shift in difficulty_check(check)
        if shift.shift_id in raw
        for answer in [read_reply(raw[shift.shift_id], shift.tickets, shift.job)]
        for ticket in shift.tickets
    ]
    table = pd.DataFrame(rows).groupby(["level", "arm"])["correct"].mean().mul(100).unstack()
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


def main(folder: Path) -> None:
    for check in (1, 2):
        if replies := load_replies(folder / f"check{check}.jsonl"):
            table = difficulty_table(check, replies)
            print(f"Check {check}, percent right\n{table.round(1)}")
            print(f"Level picked by the rule: {choose_difficulty(table)}\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
