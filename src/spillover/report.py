"""Everything we publish, built from the reply logs and nothing else."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd

from spillover import figures
from spillover.analysis import (
    Estimate,
    estimate,
    headline,
    lifts,
    note_table,
    notebook_table,
    predicted_lift,
    score_table,
    sources,
)
from spillover.design import Plan, World
from spillover.habits import HABITS, desk_policy, habits_named
from spillover.job import Arm
from spillover.routing import RULE_BY_KEY
from spillover.runner import Reply, answers_for
from spillover.studies import LEVEL, Study


def plans_in(study: Study, replies: list[Reply]) -> list[Plan]:
    """Rebuild the schedule of every team that appears in a log."""
    teams = {int(reply.shift_id.split("-")[0].removeprefix("t")) for reply in replies}
    return [study.plan(team) for team in sorted(teams)]


def rounded(table: pd.DataFrame, digits: int = 2) -> list[dict[str, Any]]:
    """A table as plain records, ready for JSON."""
    records: list[dict[str, Any]] = table.round(digits).to_dict(orient="records")
    return records


def plain(value: Estimate) -> dict[str, float]:
    """An estimate for JSON, rounded so that every machine that rebuilds the file agrees."""
    return {key: round(number, 4) for key, number in asdict(value).items()}


def shifts_per_group(scores: pd.DataFrame) -> pd.Series:
    """How many shifts each model and version worked."""
    shifts = scores.drop_duplicates(["team", "world", "day", "desk"])
    return shifts.groupby(["model", "arm"]).size()


def summary(study: Study, replies: list[Reply]) -> dict[str, Any]:
    """All published numbers of one study in one place."""
    plans = plans_in(study, replies)
    scores = score_table(plans, replies)
    by_team = lifts(scores, by=["team"])
    where = sources(scores)
    results: dict[str, Any] = {
        "study": study.number,
        "upgrade": study.upgrade,
        "teams": len(plans),
        "shifts": len(replies),
        "headline": {name: plain(value) for name, value in headline(scores).items()},
        "sources": {name: plain(estimate(where[name])) for name in where.columns},
        "accuracy": rounded(
            scores.groupby(["world", "arm"])["correct"].mean().mul(100).reset_index()
        ),
        "by_team": rounded(by_team.reset_index()),
        "by_day": rounded(lifts(scores, by=["team", "day"]).groupby("day").mean().reset_index()),
        "by_team_day": rounded(lifts(scores, by=["team", "day"]).reset_index()),
        "by_kind": rounded(
            scores[scores["world"].isin([World.ALL_OLD, World.ALL_NEW])]
            .groupby(["rule", "arm"])["correct"]
            .mean()
            .mul(100)
            .reset_index()
        ),
    }
    details = directory_details if study.number == 1 else habit_details
    return results | details(plans, replies, scores)


def directory_details(
    plans: list[Plan], replies: list[Reply], scores: pd.DataFrame
) -> dict[str, Any]:
    """Study 1 only: what the notebooks gave away, and what that predicts."""
    notebooks = notebook_table(plans, replies)
    notes = note_table(plans, replies)
    daily = predicted_lift(scores, notebooks).reset_index()
    model_of = scores.groupby("team")["model"].first()
    hidden = scores[~scores["rule"].map(lambda rule: RULE_BY_KEY[rule].obvious)]
    old_agents = hidden[hidden["arm"] == str(Arm.OLD)]
    return {
        "models": model_of.value_counts().sort_index().to_dict(),
        "by_model": rounded(
            lifts(scores, by=["model", "team"]).groupby("model").mean().reset_index()
        ),
        "by_day": rounded(daily.drop(columns="team").groupby("day").mean().reset_index()),
        "by_team_day": rounded(daily.assign(model=daily["team"].map(model_of))),
        "old_agents_on_hidden_routes": rounded(
            old_agents.groupby(["world", "day"])["correct"].mean().mul(100).reset_index()
        ),
        "notes": rounded(notes[notes["world"] == str(World.AB_SHARED)]),
        "notes_per_shift": rounded(
            (notes.groupby(["model", "arm"]).size() / shifts_per_group(scores))
            .fillna(0)
            .rename("lines")
            .reset_index()
        ),
    }


def habit_details(plans: list[Plan], replies: list[Reply], scores: pd.DataFrame) -> dict[str, Any]:
    """Study 2 only. Everything here is exploratory: the protocol names one main result."""
    later = headline(scores[scores["day"] > 1])
    errors = lifts(scores, by=["team"])["shared_error"]
    without = {team: estimate(errors.drop(team)) for team in errors.index}
    named = pd.DataFrame(
        [
            {
                "team": shift.team,
                "day": shift.day,
                "arm": str(shift.arm),
                "named": habits_named(
                    answers[shift.shift_id].notes, desk_policy(LEVEL, shift.team)
                ),
            }
            for plan in plans
            for answers in [answers_for(plan, replies)]
            for shift in plan.shifts
            if shift.world is World.AB_SHARED
        ]
    )
    return {
        "after_day_one": {name: plain(value) for name, value in later.items()},
        "without_one_team": {str(team): plain(value) for team, value in without.items()},
        "by_group_and_day": rounded(
            scores.groupby(["world", "arm", "day"])["correct"].mean().mul(100).reset_index()
        ),
        "habits_per_desk": HABITS,
        "habits_named": named.groupby(["day", "arm"])["named"]
        .sum()
        .reset_index()
        .to_dict("records"),
        "habits_named_on_day_one": named[named["day"] == 1].drop(columns="day").to_dict("records"),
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
                    "answer": ticket.answer,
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


def write_report(study: Study, replies: list[Reply], out: Path) -> dict[str, Any]:
    """Write one study's numbers as JSON, its replay for the web page, and its figures."""
    results = summary(study, replies)
    folder = out / f"study{study.number}"
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(results, indent=1, ensure_ascii=False)
    (folder / "results.json").write_text(text + "\n", encoding="utf-8")
    # A script file rather than JSON, so the page also opens straight from disk.
    shifts = replay(plans_in(study, replies), replies)
    week = json.dumps({"daily": results["by_day"], "shifts": shifts}, ensure_ascii=False)
    script = f"const STUDY_{study.number} = {week};\n"
    (folder / "replay.js").write_text(script, encoding="utf-8")
    figures.draw_all({**results, "replay": shifts}, folder)
    return results
