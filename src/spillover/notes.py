"""Study 1 only. Read the notebook as a colleague would: which routes does it give away?"""

from __future__ import annotations

import re
from collections.abc import Iterable

from spillover.routing import HIDDEN_RULES, RULE_BY_KEY, RULES, TEAMS

TEAM_PATTERN = re.compile(r"\b(" + "|".join(TEAMS) + r")\b", flags=re.IGNORECASE)
TEAM_BY_LOWER = {team.lower(): team for team in TEAMS}


def routes_in(line: str) -> dict[str, str]:
    """The routes a note states, as ``{message type: team}``, whether they are right or wrong.

    One line can hold several routes, so each team name is paired with the words next to it. Those
    are the words after it in "Juniper: tent poles" and "Juniper=tent poles", and the words before
    it in every other line, as in "tent poles go to Juniper".

    Examples
    --------
    >>> routes_in("Cedar soles to Mill Street; dead Beacon lamps to Almanac")
    {'peeling_sole': 'Mill Street', 'dead_headlamp': 'Almanac'}
    >>> routes_in("Per directory: Juniper=broken poles; Redwood=feathers")
    {'broken_pole': 'Juniper', 'leaking_down': 'Redwood'}
    """
    mentions = list(TEAM_PATTERN.finditer(line))
    if not mentions:
        return {}
    team_first = re.match(r"\s*[=:]", line[mentions[0].end() :]) is not None
    starts = [mention.start() for mention in mentions]
    ends = [mention.end() for mention in mentions]
    if team_first:
        windows = zip(ends, [*starts[1:], len(line)], strict=True)
    else:
        windows = zip([0, *ends[:-1]], starts, strict=True)

    routes: dict[str, str] = {}
    for mention, (start, end) in zip(mentions, windows, strict=True):
        words = line[start:end]
        for rule in RULES:
            if re.search(rule.cue, words, flags=re.IGNORECASE):
                routes[rule.key] = TEAM_BY_LOWER[mention.group(1).lower()]
    return routes


def routes_written(notebook: Iterable[str]) -> dict[str, str]:
    """Every route a notebook states. If two lines disagree, the later one wins."""
    routes: dict[str, str] = {}
    for line in notebook:
        routes.update(routes_in(line))
    return routes


def share_given_away(notebook: Iterable[str]) -> float:
    """Share of the hidden routes that the notebook states correctly."""
    routes = routes_written(notebook)
    correct = [key for key, team in routes.items() if RULE_BY_KEY[key].team == team]
    return sum(rule.key in correct for rule in HIDDEN_RULES) / len(HIDDEN_RULES)
