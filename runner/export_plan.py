"""Write the pilot's schedule as JSON, so the browser runner sends exactly the prompts we score.

Usage: python runner/export_plan.py > runner/plan.json
"""

from __future__ import annotations

import json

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


def main() -> None:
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
    print(json.dumps({"settings": settings, "shifts": shifts}, ensure_ascii=False))


if __name__ == "__main__":
    main()
