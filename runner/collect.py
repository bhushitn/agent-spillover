"""Turn the replies that the runner page stored into the log that the package reads.

Usage: python runner/collect.py {1,2,check} exported.jsonl data/study2/replies.jsonl [--extra 1]

Fails if a stored prompt differs from the one Python would have sent, so a log can only hold answers
to the questions in this repository.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from spillover.briefs import EMPTY_NOTEBOOK, render_brief
from spillover.job import NOTEBOOK_SLOT, Arm
from spillover.refunds import refund_desk
from spillover.runner import Reply, next_shifts, save_replies
from spillover.studies import STUDY_1, Study, difficulty_check, study_2

Stored = dict[str, dict[str, Any]]


def read_export(source: Path) -> Stored:
    """The page's documents, keyed by shift. Other lines of the export are skipped."""
    lines = source.read_text(encoding="utf-8").splitlines()
    documents = [json.loads(line) for line in lines if line.startswith("{") and "shift_id" in line]
    return {document["id"]: document["data"] for document in documents}


def checked(row: dict[str, Any], prompt: str, model: str) -> Reply:
    """A stored reply, provided that the right model answered the right prompt."""
    if row["brief"] != prompt or row["model"] != model:
        raise SystemExit(
            f"{row['shift_id']} answered a different prompt or came from another model"
        )
    return Reply(row["model"], row["shift_id"], row["raw"])


def study_replies(study: Study, stored: Stored) -> list[Reply]:
    ordered: list[Reply] = []
    for plan in study.plans():
        replies: list[Reply] = []
        while batch := next_shifts(plan, replies):
            ready = [(shift, book) for shift, book in batch if shift.shift_id in stored]
            replies += [
                checked(stored[shift.shift_id], render_brief(shift, book), study.model_for(shift))
                for shift, book in ready
            ]
            if len(ready) < len(batch):
                break
        ordered += replies
    return ordered


def check_replies(stored: Stored) -> list[Reply]:
    return [
        checked(
            stored[shift.shift_id],
            refund_desk(shift.extra)
            .brief(shift.tickets, Arm.OLD)
            .replace(NOTEBOOK_SLOT, EMPTY_NOTEBOOK),
            shift.model,
        )
        for shift in difficulty_check()
        if shift.shift_id in stored
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("1", "2", "check"))
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--extra", type=int, default=1)
    args = parser.parse_args()
    stored = read_export(args.source)
    if args.what == "check":
        replies = check_replies(stored)
    else:
        replies = study_replies(STUDY_1 if args.what == "1" else study_2(args.extra), stored)

    args.target.unlink(missing_ok=True)
    save_replies(replies, args.target)
    calls = len({row["shared_with"] for row in stored.values()})
    repeats = sum(row["attempts"] > 1 for row in stored.values())
    print(f"{len(replies)} of {len(stored)} replies saved, {calls} calls, {repeats} asked twice")


if __name__ == "__main__":
    main()
