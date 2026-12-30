"""Plant an effect we know, then check that the estimators find it."""

import numpy as np
import pytest

from spillover.analysis import (
    estimate,
    headline,
    lifts,
    notebook_table,
    predicted_lift,
    score_table,
    sign_flip_p,
    sources,
)
from spillover.backends import ScriptedClerk, ScriptedRouter
from spillover.runner import run_plan
from spillover.studies import STUDY_1, study_2

TEAMS = range(1, 41)
GUESS = 0.1
# Seven of nine routes are hidden, and a guess is right one time in ten.
TRUE_EFFECT = 100 * 7 / 9 * (1 - GUESS)


def simulate(share_rate):
    plans = [STUDY_1.plan(team) for team in TEAMS]
    backend = ScriptedRouter(share_rate=share_rate, guess_rate=GUESS)
    replies = [reply for plan in plans for reply in run_plan(plan, backend)]
    return plans, replies, score_table(plans, replies)


@pytest.fixture(scope="module")
def silent():
    return simulate(share_rate=0.0)


@pytest.fixture(scope="module")
def chatty():
    return simulate(share_rate=1.0)


def test_both_tests_are_right_when_nobody_writes(silent):
    result = headline(silent[2])
    assert result["launch"].mean == pytest.approx(TRUE_EFFECT, abs=2)
    assert result["shared"].mean == pytest.approx(result["launch"].mean, abs=2.5)
    assert result["split"].mean == pytest.approx(result["launch"].mean, abs=2.5)


def test_shared_notes_hide_the_effect_and_split_notes_do_not(chatty):
    result = headline(chatty[2])
    assert result["shared_error"].high < -30
    assert abs(result["split_error"].mean) < 3


def test_lift_shrinks_as_the_notebook_fills(chatty):
    daily = lifts(chatty[2], by=["day"])["shared"]
    # Three routes a day: four hidden routes left on day 2, one on day 3, none on day 4.
    expected = TRUE_EFFECT * np.array([7, 4, 1, 0]) / 7
    assert daily.to_numpy() == pytest.approx(expected, abs=4)


def test_the_notebook_predicts_the_measured_lift(chatty):
    plans, replies, scores = chatty
    table = predicted_lift(scores, notebook_table(plans, replies)).groupby("day").mean()
    assert table["predicted"].to_numpy() == pytest.approx(table["shared"].to_numpy(), abs=5)


def test_a_better_model_leaks_only_through_tips_that_work():
    study = study_2(1)
    plans = [study.plan(team) for team in TEAMS]

    def shared_error(tip_value):
        clerk = ScriptedClerk(old_skill=0.6, new_skill=0.9, tip_value=tip_value)
        replies = [reply for plan in plans for reply in run_plan(plan, clerk)]
        scores = score_table(plans, replies)
        parts = sources(scores).mean()
        total = headline(scores)["shared_error"].mean
        assert parts.sum() == pytest.approx(total)
        return total

    assert shared_error(tip_value=0.0) == pytest.approx(0, abs=3)
    # Nine kinds of parcel, three tips a day: a control agent has 0, 3, 6 and then all 9 tips.
    assert shared_error(tip_value=1.0) == pytest.approx(-30 * (0 + 3 + 6 + 9) / 36, abs=4)


def test_sign_flip_floor_with_six_teams():
    assert sign_flip_p([-30, -28, -41, -35, -22, -30]) == pytest.approx(2 / 64)
    assert sign_flip_p([1, -1, 1, -1]) == 1


def test_interval_covers_the_truth_about_95_percent_of_the_time():
    rng = np.random.default_rng(7)
    results = [estimate(rng.normal(5, 10, size=6)) for _ in range(2000)]
    assert np.mean([r.low <= 5 <= r.high for r in results]) == pytest.approx(0.95, abs=0.015)
