"""The notebook reader decides how much of the upgrade leaked, so it gets its own tests."""

import pytest

from spillover.notes import routes_in, routes_written, share_given_away
from spillover.routing import HIDDEN_RULES, RULES


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: rule.key)
def test_reads_every_directory_line(rule):
    assert routes_in(rule.directory_line) == {rule.key: rule.team}


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (
            "Juniper: tent poles. Redwood: feathers",
            {"broken_pole": "Juniper", "leaking_down": "Redwood"},
        ),
        (
            "tent poles -> Juniper; feathers -> Redwood",
            {"broken_pole": "Juniper", "leaking_down": "Redwood"},
        ),
        (
            "Per directory: Mill Street=peeling Cedar soles; Almanac=dead Beacon lamps",
            {"peeling_sole": "Mill Street", "dead_headlamp": "Almanac"},
        ),
        ("Be kind to customers.", {}),
        ("Ask Harrow when unsure.", {}),
    ],
)
def test_reads_several_routes_in_one_line(line, expected):
    assert routes_in(line) == expected


def test_a_wrong_route_is_read_but_not_counted():
    assert routes_in("Rope returns go to Saltbox") == {"used_rope": "Saltbox"}
    assert share_given_away(["Rope returns go to Saltbox"]) == 0


def test_the_later_line_wins():
    assert routes_written(["Ropes to Saltbox", "Ropes to Bellwether"]) == {
        "used_rope": "Bellwether"
    }


def test_share_counts_hidden_routes_only():
    assert share_given_away([rule.directory_line for rule in RULES if rule.obvious]) == 0
    assert share_given_away([rule.directory_line for rule in HIDDEN_RULES]) == 1
