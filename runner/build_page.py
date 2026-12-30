"""Build the page that runs a study, with the exact prompts that Python would send.

Usage: python runner/build_page.py {1,2,check} page.html [--extra 1]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from spillover.briefs import EMPTY_NOTEBOOK, brief_template
from spillover.job import MAX_NOTE_LINES, NOTEBOOK_SLOT, Arm
from spillover.refunds import refund_desk
from spillover.studies import STUDY_1, Study, difficulty_check, study_2

COMMON = {"slot": NOTEBOOK_SLOT, "empty": EMPTY_NOTEBOOK, "maxNotes": MAX_NOTE_LINES}


def study_schedule(study: Study) -> dict[str, Any]:
    """Every shift of a study, with its brief, notebook, model and answer key."""
    settings = {
        **COMMON,
        "collection": "replies" if study.number == 1 else "study2",
        "clean": "text" if study.number == 1 else "amount",
        "effort": study.effort,
        "title": f"Study {study.number}: the upgrade is {study.upgrade}",
    }
    shifts = [
        {
            "id": shift.shift_id,
            "team": shift.team,
            "model": study.model_for(shift),
            "world": str(shift.world),
            "day": shift.day,
            "desk": shift.desk,
            "arm": str(shift.arm),
            "notebook": shift.notebook,
            "brief": brief_template(shift),
            "answers": {ticket.ticket_id: ticket.answer for ticket in shift.tickets},
        }
        for plan in study.plans()
        for shift in plan.shifts
    ]
    return {"settings": settings, "shifts": shifts}


def check_schedule() -> dict[str, Any]:
    """The difficulty check, laid out as one day of shifts that nobody else reads."""
    settings = {
        **COMMON,
        "collection": "check",
        "clean": "amount",
        "effort": study_2(0).effort,
        "title": "Study 2: how hard should the parcels be?",
    }
    shifts = [
        {
            "id": shift.shift_id,
            "team": shift.extra + 1,
            "model": shift.model,
            "world": "check",
            "day": 1,
            "desk": shift.pile,
            "arm": str(Arm.NEW if shift.shift_id.endswith("new") else Arm.OLD),
            "notebook": shift.shift_id,
            "brief": refund_desk(shift.extra).brief(shift.tickets, Arm.OLD),
            "answers": {ticket.ticket_id: ticket.answer for ticket in shift.tickets},
        }
        for shift in difficulty_check()
    ]
    return {"settings": settings, "shifts": shifts}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("1", "2", "check"))
    parser.add_argument("page", type=Path)
    parser.add_argument("--extra", type=int, default=1)
    args = parser.parse_args()
    if args.what == "check":
        schedule = check_schedule()
    else:
        schedule = study_schedule(STUDY_1 if args.what == "1" else study_2(args.extra))
    template = Path(__file__).with_name("page.template.html").read_text(encoding="utf-8")
    # An escaped "<" keeps the browser from ever reading a prompt as markup.
    plan = json.dumps(schedule, ensure_ascii=False).replace("<", "\\u003c")
    args.page.write_text(template.replace("/*PLAN*/", plan), encoding="utf-8")


if __name__ == "__main__":
    main()
