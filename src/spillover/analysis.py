"""Turn replies into the four numbers that matter, with honest uncertainty.

The team is the unit everywhere. Agents that share a notebook influence each other, so their shifts
are not independent observations and counting them as such would make every interval too narrow.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import product

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike
from scipy import stats

from spillover.design import Plan, World
from spillover.job import Arm
from spillover.notes import routes_in, share_given_away
from spillover.routing import RULE_BY_KEY
from spillover.runner import Reply, answers_for, notebooks_before

POINTS = 100.0
EXACT_FLIP_LIMIT = 12


@dataclass(frozen=True)
class Estimate:
    """A mean over teams, with a 95% t interval and a sign-flip p value against zero."""

    mean: float
    low: float
    high: float
    p_value: float
    teams: int


def score_table(plans: Iterable[Plan], replies: Iterable[Reply]) -> pd.DataFrame:
    """One row per ticket: who worked it, where, and whether the decision was right."""
    recorded = list(replies)
    model_of = {reply.shift_id: reply.model for reply in recorded}
    rows = [
        {
            "team": shift.team,
            "model": model_of[shift.shift_id],
            "world": str(shift.world),
            "day": shift.day,
            "desk": shift.desk,
            "arm": str(shift.arm),
            "rule": ticket.rule_key,
            "correct": answers[shift.shift_id].decisions[ticket.ticket_id] == ticket.answer,
        }
        for plan in plans
        for answers in [answers_for(plan, recorded)]
        for shift in plan.shifts
        if shift.shift_id in answers
        for ticket in shift.tickets
    ]
    return pd.DataFrame(rows)


def lifts(scores: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Launch effect and both A/B lifts, in points of accuracy, for each group in ``by``.

    Columns
    -------
    launch
        Everyone new minus everyone old: what a full launch would do.
    shared, split
        New minus old agents inside the A/B test with a shared notebook, or with one per version.
    shared_error, split_error
        How far each test lands from the launch effect.
    """
    accuracy = (
        scores.groupby([*by, "world", "arm"])["correct"]
        .mean()
        .mul(POINTS)
        .unstack(["world", "arm"])
    )
    old, new = str(Arm.OLD), str(Arm.NEW)
    table = pd.DataFrame(
        {
            "launch": accuracy[World.ALL_NEW, new] - accuracy[World.ALL_OLD, old],
            "shared": accuracy[World.AB_SHARED, new] - accuracy[World.AB_SHARED, old],
            "split": accuracy[World.AB_SPLIT, new] - accuracy[World.AB_SPLIT, old],
        }
    )
    return table.assign(
        shared_error=table["shared"] - table["launch"],
        split_error=table["split"] - table["launch"],
    )


def sign_flip_p(differences: ArrayLike, draws: int = 20_000, seed: int = 0) -> float:
    """Two-sided p value for a mean of zero, from flipping the teams' signs.

    Up to twelve teams, every possible flip is tried and the result is exact. With six teams there
    are 64 flips, so the smallest possible value is 2/64 = 0.031. Above twelve, flips are random.
    """
    values = np.asarray(differences, dtype=float)
    observed = abs(values.mean()) - 1e-9
    if values.size <= EXACT_FLIP_LIMIT:
        flips = np.array(list(product((-1.0, 1.0), repeat=values.size)))
        return float(np.mean(np.abs(flips @ values) / values.size >= observed))
    flips = np.random.default_rng(seed).choice((-1.0, 1.0), size=(draws, values.size))
    extreme = int(np.sum(np.abs(flips @ values) / values.size >= observed))
    return (extreme + 1) / (draws + 1)


def estimate(per_team: ArrayLike) -> Estimate:
    """Mean over teams with its uncertainty."""
    values = np.asarray(per_team, dtype=float)
    mean, half = float(values.mean()), 0.0
    if values.size > 1:
        half = float(stats.sem(values) * stats.t.ppf(0.975, values.size - 1))
    return Estimate(mean, mean - half, mean + half, sign_flip_p(values), int(values.size))


def notebook_table(plans: Iterable[Plan], replies: Iterable[Reply]) -> pd.DataFrame:
    """For each team, world, notebook and morning: how much of the directory is already in it."""
    recorded = list(replies)
    rows = []
    for plan in plans:
        answers = answers_for(plan, recorded)
        books = sorted({(str(shift.world), shift.notebook) for shift in plan.shifts})
        for day in range(1, plan.days + 1):
            morning = notebooks_before(plan, day, answers)
            rows += [
                {
                    "team": plan.team,
                    "world": world,
                    "notebook": book,
                    "day": day,
                    "lines": len(morning.get(book, [])),
                    "given_away": share_given_away(morning.get(book, [])),
                }
                for world, book in books
            ]
    return pd.DataFrame(rows)


def predicted_lift(scores: pd.DataFrame, notebooks: pd.DataFrame) -> pd.DataFrame:
    """Prediction 4: launch effect times the share of the upgrade that is still private."""
    daily = lifts(scores, by=["team", "day"])
    in_shared_test = notebooks["world"] == str(World.AB_SHARED)
    shared = notebooks[in_shared_test].set_index(["team", "day"])
    predicted = daily["launch"] * (1 - shared["given_away"])
    return daily.assign(given_away=shared["given_away"], predicted=predicted)


def note_table(plans: Iterable[Plan], replies: Iterable[Reply]) -> pd.DataFrame:
    """Every line that agents wrote, with the routes it states and how many are right."""
    recorded = list(replies)
    model_of = {reply.shift_id: reply.model for reply in recorded}
    rows = []
    for plan in plans:
        answers = answers_for(plan, recorded)
        for shift in plan.shifts:
            for line in answers[shift.shift_id].notes if shift.shift_id in answers else ():
                routes = routes_in(line)
                hidden = {k: v for k, v in routes.items() if not RULE_BY_KEY[k].obvious}
                rows.append(
                    {
                        "team": shift.team,
                        "model": model_of[shift.shift_id],
                        "world": str(shift.world),
                        "day": shift.day,
                        "arm": str(shift.arm),
                        "line": line,
                        "hidden_routes": len(hidden),
                        "right_routes": sum(RULE_BY_KEY[k].team == v for k, v in hidden.items()),
                    }
                )
    columns = ["team", "model", "world", "day", "arm", "line", "hidden_routes", "right_routes"]
    return pd.DataFrame(rows, columns=columns)


def sources(scores: pd.DataFrame) -> pd.DataFrame:
    """Where the shared test's error comes from, per team, in points.

    The gap between two groups shrinks when the control group gets better, when the treatment group
    gets worse, or both. The two columns add up to ``shared_error``.
    """
    accuracy = (
        scores.groupby(["team", "world", "arm"])["correct"].mean().mul(POINTS).unstack([1, 2])
    )
    old, new = str(Arm.OLD), str(Arm.NEW)
    return pd.DataFrame(
        {
            "control_better": accuracy[World.ALL_OLD, old] - accuracy[World.AB_SHARED, old],
            "treatment_worse": accuracy[World.AB_SHARED, new] - accuracy[World.ALL_NEW, new],
        }
    )


def headline(scores: pd.DataFrame) -> Mapping[str, Estimate]:
    """The estimates the protocol asks for, over the whole week."""
    per_team = lifts(scores, by=["team"])
    return {name: estimate(per_team[name]) for name in per_team.columns}
