"""Build the page that runs a study, with the exact prompts that Python would send.

Usage: python runner/build_page.py {1,2} page.html
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from spillover.briefs import EMPTY_NOTEBOOK, brief_template
from spillover.difficulty import GAP_AT_LEAST, NEW_AT_LEAST, OLD_AT_LEAST
from spillover.habits import LEVELS
from spillover.job import MAX_NOTE_LINES, NOTEBOOK_SLOT, Arm
from spillover.studies import STUDY_1, Study, difficulty_check, study_2

COMMON = {"slot": NOTEBOOK_SLOT, "empty": EMPTY_NOTEBOOK, "maxNotes": MAX_NOTE_LINES}
Record = dict[str, Any]


def study_shifts(study: Study) -> list[Record]:
    """Every shift of a study, with its brief, notebook, model and answer key."""
    return [
        {
            "id": shift.shift_id,
            "team": shift.team,
            "model": study.model_for(shift),
            "world": str(shift.world),
            "day": shift.day,
            "arm": str(shift.arm),
            "notebook": shift.notebook,
            "brief": brief_template(shift),
            "answers": {ticket.ticket_id: ticket.answer for ticket in shift.tickets},
        }
        for plan in study.plans()
        for shift in plan.shifts
    ]


def check_shifts() -> list[Record]:
    """The second difficulty check, laid out as one day of shifts whose notes nobody reads."""
    return [
        {
            "id": shift.shift_id,
            "team": shift.level,
            "model": shift.model,
            "world": "check",
            "day": 1,
            "arm": shift.arm,
            "notebook": shift.shift_id,
            "brief": shift.job.brief(shift.pile, Arm.OLD),
            "answers": {ticket.ticket_id: ticket.answer for ticket in shift.tickets},
        }
        for shift in difficulty_check(2)
    ]


def page_data(number: int) -> Record:
    """What the page needs. Study 2 ships every level, and the page applies the fixed rule."""
    if number == 1:
        study, stages = STUDY_1, {"study": study_shifts(STUDY_1)}
    else:
        study = study_2(0)
        levels = {str(level): study_shifts(study_2(level)) for level in range(len(LEVELS))}
        stages = {"check": check_shifts(), **levels}
    settings = {
        **COMMON,
        "title": f"Study {number}: the upgrade is {study.upgrade}",
        "clean": "text" if number == 1 else "amount",
        "effort": study.effort,
        "rule": {"new": NEW_AT_LEAST, "old": OLD_AT_LEAST, "gap": GAP_AT_LEAST},
        "collection": "replies" if number == 1 else "study2",
        "levels": [level.name for level in LEVELS],
    }
    # Four worlds share each prompt, so prompts are stored once and looked up by number.
    texts: dict[str, int] = {}
    for shifts in stages.values():
        for shift in shifts:
            shift["brief"] = texts.setdefault(shift["brief"], len(texts))
    return {"settings": settings, "texts": list(texts), "stages": stages}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=int, choices=(1, 2))
    parser.add_argument("page", type=Path)
    args = parser.parse_args()
    template = Path(__file__).with_name("page.template.html").read_text(encoding="utf-8")
    # An escaped "<" keeps the browser from ever reading a prompt as markup.
    plan = json.dumps(page_data(args.study), ensure_ascii=False).replace("<", "\\u003c")
    args.page.write_text(template.replace("/*PLAN*/", plan), encoding="utf-8")


if __name__ == "__main__":
    main()
