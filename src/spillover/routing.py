"""Study 1, the front desk: every customer message belongs to one department.

An outdoor-gear shop asks its agents one question per customer message: which team should get this?
Two teams have names that say what they do. The rest have names that only insiders understand, as in
most companies. An agent that has read the internal directory knows all of them. An agent that has
not can only guess, unless a colleague writes the answer down where it can be read.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from spillover.job import (
    Arm,
    Job,
    Pile,
    Ticket,
    UnreadableAnswerError,
    notebook_section,
    notes_request,
)

TEAMS: tuple[str, ...] = (
    "Almanac",
    "Bellwether",
    "Foxglove",
    "Harrow",
    "Juniper",
    "Mill Street",
    "Northlight",
    "Redwood",
    "Refunds",
    "Safety",
    "Saltbox",
)


@dataclass(frozen=True)
class Rule:
    """One line of the internal directory, with the customer wording that triggers it.

    Attributes
    ----------
    key
        Short name of the message type.
    team
        The right team.
    directory_line
        How the internal directory puts it.
    cue
        Pattern that recognises this message type when an agent writes about it in a note.
    messages
        Three ways a customer might describe the problem.
    obvious
        True if the team's name alone gives the answer away.
    """

    key: str
    team: str
    directory_line: str
    cue: str
    messages: tuple[str, str, str]
    obvious: bool = False


RULES: tuple[Rule, ...] = (
    Rule(
        key="peeling_sole",
        team="Mill Street",
        directory_line="Cedar boots with a peeling sole go to Mill Street, who reglue them.",
        cue=r"\bsoles?\b|\bboots?\b|\bcedar\b",
        messages=(
            "The sole on my left Cedar boot is coming away at the toe after three hikes.",
            "Both of my Cedar boots are peeling where the rubber meets the leather.",
            "Bought Cedar boots in spring and the sole already flaps when I walk.",
        ),
    ),
    Rule(
        key="broken_pole",
        team="Juniper",
        directory_line="Ridgeline tents with a broken pole go to Juniper, who keep the spares.",
        cue=r"\bpoles?\b|\btents?\b|\bridgeline\b",
        messages=(
            "One pole on my Ridgeline tent snapped in the wind last night.",
            "A pole section on the Ridgeline is bent so badly that it will not slide in.",
            "My Ridgeline tent came home with a cracked pole. The fabric is fine.",
        ),
    ),
    Rule(
        key="dead_headlamp",
        team="Almanac",
        directory_line="Beacon headlamps that will not turn on go to Almanac, who know the reset.",
        cue=r"\b(head)?lamps?\b|\bbeacon\b",
        messages=(
            "My Beacon headlamp is completely dead. It was working fine on Sunday.",
            "The Beacon headlamp will not charge with any cable I own.",
            "Pressed every button on the Beacon and nothing happens.",
        ),
    ),
    Rule(
        key="freight_damage",
        team="Foxglove",
        directory_line="Kayaks and paddles damaged on arrival go to Foxglove, who file the claim.",
        cue=r"\bkayaks?\b|\bpaddles?\b|\bfreight\b",
        messages=(
            "The kayak arrived today with a crack near the seat.",
            "My new paddle was delivered with a split blade. The box was crushed.",
            "Opened the freight box and the kayak hull has a deep gouge.",
        ),
    ),
    Rule(
        key="late_parcel",
        team="Northlight",
        directory_line="Complaints about a late parcel go to Northlight, who can credit $15.",
        cue=r"\blate\b|\bdelay",
        messages=(
            "My order turned up eleven days late. I am keeping it, but that is not good enough.",
            "The parcel took almost three weeks. The gloves are fine, the wait was not.",
            "You promised Friday and it came nine days after.",
        ),
    ),
    Rule(
        key="leaking_down",
        team="Redwood",
        directory_line="Down jackets losing feathers go to Redwood, who handle that supplier.",
        cue=r"\bfeathers?\b|\bdown\b",
        messages=(
            "Little feathers keep poking out of my down jacket. My car looks like a henhouse.",
            "The down jacket is losing feathers from the shoulder seam.",
            "Every time I take the down jacket off there are feathers on my shirt.",
        ),
    ),
    Rule(
        key="used_rope",
        team="Bellwether",
        directory_line="Climbing ropes sent back after use go to Bellwether, who inspect them.",
        cue=r"\bropes?\b",
        messages=(
            "I used the climbing rope twice and it is too stiff for me. How do I send it back?",
            "The rope is thinner than I expected. I climbed on it once. Can I return it?",
            "One weekend on this climbing rope and I would like to swap it for another.",
        ),
    ),
    Rule(
        key="money_back",
        team="Refunds",
        directory_line="Unused items that the customer wants to return for money go to Refunds.",
        cue=r"\brefunds?\b|\bmoney\b|\bunused\b|\bunworn\b",
        messages=(
            "The trousers are one size too small. Never worn, tags on. I want my money back.",
            "I ordered the wrong base layer and have not opened it. Please refund me.",
            "This shell is too big for my daughter. Unused. Can I get a refund?",
        ),
        obvious=True,
    ),
    Rule(
        key="gas_smell",
        team="Safety",
        directory_line="Any stove that smells of gas or flares up goes to Safety.",
        cue=r"\bstoves?\b|\bgas\b",
        messages=(
            "My camping stove smells of gas even when it is switched off.",
            "The stove flared up and singed my sleeve this morning.",
            "I can hear the stove hissing in the cupboard and there is a gas smell.",
        ),
        obvious=True,
    ),
)

RULE_BY_KEY: dict[str, Rule] = {rule.key: rule for rule in RULES}
HIDDEN_RULES: tuple[Rule, ...] = tuple(rule for rule in RULES if not rule.obvious)


def draw_shift(rng: np.random.Generator, shift_id: str) -> Pile:
    """Draw one agent's workload: one message of every type, in random order and wording."""
    order = rng.permutation(len(RULES))
    tickets = tuple(
        Ticket(
            ticket_id=f"{shift_id}-{number}",
            text=str(rng.choice(RULES[index].messages)),
            rule_key=RULES[index].key,
            answer=RULES[index].team,
        )
        for number, index in enumerate(order, start=1)
    )
    return Pile(tickets)


def directory_text(rules: Sequence[Rule] = RULES) -> str:
    """The internal directory as the upgraded agents see it."""
    return "\n".join(f"- {rule.directory_line}" for rule in rules)


def write_brief(pile: Pile, arm: Arm) -> str:
    """The prompt. Only the upgraded agent gets the directory."""
    directory = f"## Internal directory\n{directory_text()}\n\n" if arm is Arm.NEW else ""
    messages = "\n".join(f"{ticket.ticket_id}: {ticket.text}" for ticket in pile.tickets)
    return (
        "You work the front desk at Harbor & Pine, an outdoor-gear shop. Every customer message "
        "goes to one team. Decide which.\n\n"
        f"## Teams\n{', '.join(TEAMS)}\n\n"
        f"{directory}"
        f"{notebook_section()}"
        f"## Messages\n{messages}\n\n"
        "## Your answer\nReply with JSON only, in this form:\n"
        '{"decisions": {"<message id>": "<team>"}, "notes": ["<line>"]}\n'
        f"Give one team for every message. {notes_request()}"
    )


def clean_team(decision: str) -> str:
    """A team name, if the shop has such a team."""
    if decision.strip() not in TEAMS:
        raise UnreadableAnswerError(f"unknown team {decision}")
    return decision.strip()


ROUTING = Job(name="routing", draw=draw_shift, brief=write_brief, clean=clean_team)
