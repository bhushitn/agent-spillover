"""Replies go in, notebooks come out, and a run can stop anywhere and carry on."""

import json

import pytest

from spillover.backends import ReplayBackend, ScriptedRouter
from spillover.briefs import parse_answer
from spillover.job import UnreadableAnswerError
from spillover.runner import (
    answers_for,
    load_replies,
    next_shifts,
    notebooks_before,
    run_plan,
    save_replies,
)
from spillover.studies import STUDY_1


@pytest.fixture
def plan():
    return STUDY_1.plan(1)


@pytest.fixture
def replies(plan):
    return run_plan(plan, ScriptedRouter())


def test_a_week_is_complete(plan, replies):
    assert {reply.shift_id for reply in replies} == {shift.shift_id for shift in plan.shifts}
    assert next_shifts(plan, replies) == []


def test_nobody_reads_notes_from_the_same_day(plan, replies):
    assert notebooks_before(plan, 1, answers_for(plan, replies)) == {}


def test_a_stopped_run_resumes_on_the_same_day(plan, replies):
    partial = [reply for reply in replies if "-d1-" in reply.shift_id][:-1]
    assert [shift.day for shift, _ in next_shifts(plan, partial)] == [1]


def test_a_recording_replays_to_the_same_log(plan, replies, tmp_path):
    save_replies(replies, tmp_path / "log.jsonl")
    loaded = load_replies(tmp_path / "log.jsonl")
    assert loaded == replies
    assert run_plan(plan, ReplayBackend.from_replies(loaded)) == replies


def test_identical_prompts_share_one_reply(plan):
    class Counting(ScriptedRouter):
        calls = 0

        def reply(self, shift, notebook):
            Counting.calls += 1
            return super().reply(shift, notebook)

    run_plan(plan, Counting(share_rate=0.0))
    # With empty notebooks, each desk and day needs one old and one new reply for all four worlds.
    assert Counting.calls == 16


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("I would rather not.", "no JSON"),
        ('{"decisions": {}}', "no decision"),
        ("{not json}", "invalid JSON"),
    ],
)
def test_unreadable_replies_are_refused(plan, raw, reason):
    with pytest.raises(UnreadableAnswerError, match=reason):
        parse_answer(raw, plan.shifts[0])


def test_unknown_team_is_refused(plan):
    shift = plan.shifts[0]
    raw = json.dumps({"decisions": {ticket.ticket_id: "Accounting" for ticket in shift.tickets}})
    with pytest.raises(UnreadableAnswerError, match="unknown team"):
        parse_answer(raw, shift)
