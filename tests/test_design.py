"""The comparison is only fair if the four worlds differ in nothing but agents and notebooks."""

from spillover.briefs import render_brief
from spillover.design import World
from spillover.job import Arm
from spillover.studies import STUDY_1


def test_every_world_gets_the_same_messages():
    plan = STUDY_1.plan(1)
    piles = {}
    for shift in plan.shifts:
        piles.setdefault((shift.day, shift.desk), set()).add(shift.tickets)
    assert all(len(versions) == 1 for versions in piles.values())


def test_each_test_day_has_one_agent_of_each_version():
    plan = STUDY_1.plan(3)
    for world in (World.AB_SHARED, World.AB_SPLIT):
        for day in range(1, plan.days + 1):
            arms = sorted(shift.arm for shift in plan.on_day(day) if shift.world is world)
            assert arms == [Arm.NEW, Arm.OLD]


def test_split_notebooks_never_mix_versions():
    shifts = [shift for shift in STUDY_1.plan(2).shifts if shift.world is World.AB_SPLIT]
    assert len({(shift.notebook, shift.arm) for shift in shifts}) == 2


def test_only_the_upgrade_shows_the_directory():
    for shift in STUDY_1.plan(1).shifts:
        assert ("## Internal directory" in render_brief(shift, [])) == (shift.arm is Arm.NEW)


def test_agents_are_never_told_about_the_test():
    text = " ".join(render_brief(shift, []) for shift in STUDY_1.plan(1).shifts).lower()
    assert not {"experiment", "a/b", "control group", "treatment", "upgrade"} & set(text.split())


def test_same_seed_same_schedule():
    assert STUDY_1.plan(4) == STUDY_1.plan(4)
    assert STUDY_1.plan(4) != STUDY_1.plan(5)
