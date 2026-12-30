"""Build the page that runs the pilot, with the exact prompts that Python would send.

Usage: python runner/build_page.py runner/page.html
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from spillover.briefs import EMPTY_NOTEBOOK, MAX_NOTE_LINES, NOTEBOOK_SLOT, brief_template
from spillover.design import make_plan

PILOT_TEAMS = {
    1: "claude-haiku-5-5",
    2: "claude-haiku-5-5",
    3: "claude-haiku-5-5",
    4: "claude-sonnet-5-6",
    5: "claude-sonnet-5-6",
    6: "claude-sonnet-5-6",
}


def schedule() -> dict[str, object]:
    """Every shift of the pilot, with its brief, notebook and answer key."""
    shifts = [
        {
            "id": shift.shift_id,
            "team": shift.team,
            "model": model,
            "world": str(shift.world),
            "day": shift.day,
            "desk": shift.desk,
            "arm": str(shift.arm),
            "notebook": shift.notebook,
            "brief": brief_template(shift),
            "answers": {ticket.ticket_id: ticket.answer for ticket in shift.tickets},
        }
        for team, model in PILOT_TEAMS.items()
        for shift in make_plan(team).shifts
    ]
    settings = {"slot": NOTEBOOK_SLOT, "empty": EMPTY_NOTEBOOK, "maxNotes": MAX_NOTE_LINES}
    return {"settings": settings, "shifts": shifts}


def main() -> None:
    template = Path(__file__).with_name("page.template.html").read_text(encoding="utf-8")
    # An escaped "<" keeps the browser from ever reading a prompt as markup.
    plan = json.dumps(schedule(), ensure_ascii=False).replace("<", "\\u003c")
    Path(sys.argv[1]).write_text(template.replace("/*PLAN*/", plan), encoding="utf-8")


if __name__ == "__main__":
    main()
