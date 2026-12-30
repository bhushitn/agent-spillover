"""What is fixed before Study 2 runs: who reads what, and the rule that picks the difficulty."""

import json

import pandas as pd
import pytest

from spillover.briefs import render_brief
from spillover.difficulty import choose_difficulty, difficulty_table
from spillover.habits import LEVELS
from spillover.job import Arm
from spillover.runner import Reply
from spillover.studies import HAIKU, SONNET, difficulty_check, study_2


def test_both_versions_read_the_same_words():
    """The upgrade is the model alone, so nothing in the prompt may give it away."""
    study = study_2(1)
    shifts = study.plan(1).shifts
    briefs = {}
    for shift in shifts:
        briefs.setdefault((shift.day, shift.desk), set()).add(render_brief(shift, []))
    assert all(len(versions) == 1 for versions in briefs.values())
    assert {(shift.arm, study.model_for(shift)) for shift in shifts} == {
        (Arm.OLD, HAIKU),
        (Arm.NEW, SONNET),
    }


def test_a_team_keeps_one_desk_all_week():
    plans = study_2(1).plans()
    assert all(len({id(shift.job) for shift in plan.shifts}) == 1 for plan in plans)


@pytest.mark.parametrize(("check", "calls"), [(1, 24), (2, 16)])
def test_a_check_is_paired(check, calls):
    shifts = difficulty_check(check)
    piles = {(shift.level, shift.number): shift.pile for shift in shifts}
    assert len(shifts) == calls == 2 * len(piles)
    assert all(shift.pile == piles[shift.level, shift.number] for shift in shifts)


def test_the_check_shares_no_parcel_list_with_the_study():
    seen = {shift.pile.background for shift in difficulty_check(2)}
    for level in range(len(LEVELS)):
        used = {shift.pile.background for plan in study_2(level).plans() for shift in plan.shifts}
        assert not seen & used


def test_the_check_is_scored_against_the_answer_key():
    replies = []
    for shift in difficulty_check(2):
        wrong = 0 if shift.model == SONNET else 2 * shift.level
        amounts = {
            ticket.ticket_id: int(ticket.answer) + (1 if number < wrong else 0)
            for number, ticket in enumerate(shift.tickets)
        }
        raw = json.dumps({"decisions": amounts, "notes": []})
        replies.append(Reply(shift.model, shift.shift_id, raw))
    table = difficulty_table(2, replies)
    assert table["gap"].tolist() == pytest.approx([0, 200 / 9, 400 / 9, 600 / 9])
    assert choose_difficulty(table) == 3


@pytest.mark.parametrize(
    ("old", "new", "choice"),
    [
        ([90, 60, 40], [100, 90, 80], 2),  # the largest gap wins
        ([60, 60, 20], [90, 90, 95], 0),  # a tie goes to the easier level, 20% is too low
        ([90, 50, 40], [100, 74, 70], None),  # small gap, then two levels too hard for the new one
        ([100, 100, 100], [100, 100, 100], None),  # what the first check found
    ],
)
def test_the_rule_for_choosing_a_level(old, new, choice):
    table = pd.DataFrame({"old": old, "new": new}, dtype=float)
    assert choose_difficulty(table.assign(gap=table["new"] - table["old"])) == choice
