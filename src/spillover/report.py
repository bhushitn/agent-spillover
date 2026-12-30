"""Everything we publish, built from the reply log and nothing else."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd

from spillover import figures
from spillover.analysis import (
    headline,
    lifts,
    note_table,
    notebook_table,
    predicted_lift,
    score_table,
)
from spillover.design import Arm, Plan, World, make_plan
from spillover.runner import Reply, answers_for


def plans_in(replies: Iterable[Reply]) -> list[Plan]:
    """Rebuild the schedules of every team that appears in a log."""
    teams = {int(reply.shift_id.split("-")[0].removeprefix("t")) for reply in replies}
    return [make_plan(team) for team in sorted(teams)]


def rounded(table: pd.DataFrame, digits: int = 2) -> list[dict[str, Any]]:
    """A table as plain records, ready for JSON."""
    records: list[dict[str, Any]] = table.round(digits).to_dict(orient="records")
    return records


def summary(replies: list[Reply]) -> dict[str, Any]:
    """All published numbers in one place."""
    plans = plans_in(replies)
    scores = score_table(plans, replies)
    notebooks = notebook_table(plans, replies)
    notes = note_table(plans, replies)
    daily = predicted_lift(scores, notebooks).reset_index()
    model_of = scores.groupby("team")["model"].first()

    hidden = scores[scores["hidden"]]
    old_agents = hidden[hidden["arm"] == str(Arm.OLD)]
    return {
        "models": model_of.value_counts().sort_index().to_dict(),
        "shifts": len(replies),
        "headline": {
            # Rounded so that the file is identical on every machine that rebuilds it.
            name: {key: round(number, 4) for key, number in asdict(value).items()}
            for name, value in headline(scores).items()
        },
        "by_model": rounded(
            lifts(scores, by=["model", "team"]).groupby("model").mean().reset_index()
        ),
        "by_team": rounded(lifts(scores, by=["model", "team"]).reset_index()),
        "by_day": rounded(daily.drop(columns="team").groupby("day").mean().reset_index()),
        "by_team_day": rounded(daily.assign(model=daily["team"].map(model_of))),
        "old_agents_on_hidden_routes": rounded(
            old_agents.groupby(["world", "day"])["correct"].mean().mul(100).reset_index()
        ),
        "notes": rounded(notes[notes["world"] == str(World.AB_SHARED)]),
        "notes_per_shift": rounded(
            (notes.groupby(["model", "arm"]).size() / scores_per_group(scores))
            .fillna(0)
            .rename("lines")
            .reset_index()
        ),
    }


def replay(plans: list[Plan], replies: list[Reply]) -> list[dict[str, Any]]:
    """Both A/B tests of every team, day by day, in the agents' own words. Feeds the web page."""
    model_of = {reply.shift_id: reply.model for reply in replies}
    return [
        {
            "team": shift.team,
            "model": model_of[shift.shift_id],
            "world": str(shift.world),
            "day": shift.day,
            "arm": str(shift.arm),
            "routed": [
                {
                    "rule": ticket.rule_key,
                    "text": ticket.text,
                    "to": answer.decisions[ticket.ticket_id],
                    "right": answer.decisions[ticket.ticket_id] == ticket.answer,
                }
                for ticket in shift.tickets
            ],
            "notes": list(answer.notes),
        }
        for plan in plans
        for answers in [answers_for(plan, replies)]
        for shift in plan.shifts
        if shift.world in (World.AB_SHARED, World.AB_SPLIT)
        for answer in [answers[shift.shift_id]]
    ]


def scores_per_group(scores: pd.DataFrame) -> pd.Series:
    """How many shifts each model and version worked."""
    shifts = scores.drop_duplicates(["team", "world", "day", "desk"])
    return shifts.groupby(["model", "arm"]).size()


def write_report(replies: list[Reply], out: Path) -> dict[str, Any]:
    """Write the numbers as JSON and draw the figures."""
    results = summary(replies)
    (out / "data").mkdir(parents=True, exist_ok=True)
    text = json.dumps(results, indent=1, ensure_ascii=False)
    (out / "data" / "pilot.json").write_text(text + "\n", encoding="utf-8")
    # A script file rather than JSON, so the page also opens straight from disk.
    shifts = replay(plans_in(replies), replies)
    week = json.dumps({"daily": results["by_day"], "shifts": shifts}, ensure_ascii=False)
    (out / "data" / "replay.js").write_text(f"const REPLAY = {week};\n", encoding="utf-8")
    figures.draw_all({**results, "replay": shifts}, out / "figures")
    return results
