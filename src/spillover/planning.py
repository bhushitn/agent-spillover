"""How precise will Study 2 be? Run it many times with scripted agents whose habits we know.

Usage: python -m spillover.planning
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from spillover.analysis import estimate, lifts, score_table
from spillover.backends import ScriptedClerk
from spillover.design import make_plan
from spillover.habits import habit_desk
from spillover.runner import run_plan
from spillover.studies import study_2

OLD_SKILL, NEW_SKILL = 0.65, 0.90
MARGIN = 10.0


def simulate_teams(tip_value: float, teams: int) -> pd.DataFrame:
    """Launch effect and both errors for many scripted teams.

    ``tip_value`` is the share of the gap between the models that a relevant tip closes.
    """
    clerk = ScriptedClerk(old_skill=OLD_SKILL, new_skill=NEW_SKILL, tip_value=tip_value, seed=5)
    plans = [make_plan(team, habit_desk(1, team), seed=777) for team in range(1, teams + 1)]
    replies = [reply for plan in plans for reply in run_plan(plan, clerk, workers=1)]
    return lifts(score_table(plans, replies), by=["team"])


def precision(tip_value: float, studies: int = 50) -> dict[str, float]:
    """Average result over repeated studies of the planned size."""
    size = len(study_2(1).teams)
    errors = simulate_teams(tip_value, studies * size)["shared_error"].to_numpy()
    results = [estimate(errors[start : start + size]) for start in range(0, errors.size, size)]
    return {
        "tip_value": tip_value,
        "shared_error": float(errors.mean()),
        "half_width": float(np.mean([(r.high - r.low) / 2 for r in results])),
        "below_zero": float(np.mean([r.high < 0 for r in results])),
        "within_margin": float(np.mean([r.low > -MARGIN and r.high < MARGIN for r in results])),
    }


if __name__ == "__main__":
    print(pd.DataFrame([precision(value) for value in (0.0, 0.5, 1.0)]).round(2).to_string())
