# Protocol for the pilot

Written on 30 December 2026, before the first model call of the pilot. Three trial shifts on an earlier version of the task came first. They showed that agents could solve that version by common sense, so the task was replaced. None of those replies are used.

## Question

A company tests an upgraded agent against the old one. Both versions work the same desk and read and write the same notebook. How far is the measured lift from what a full launch would do, and does giving each version its own notebook fix it?

## Setup

- **Job.** Route nine customer messages to one of eleven teams. Two routes are obvious from the team's name. Seven are not.
- **Upgrade.** The new agent can read the internal directory, which holds all nine routes. The old agent cannot. Same model on both sides.
- **Notebook.** Agents see it at the start of a shift and may add up to three lines at the end. Nobody is told to share, and nobody is told that a test is running.
- **Week.** Four days, two agents a day. Agents on the same day cannot see each other's new notes.
- **Four worlds, same messages.** A/B test with a shared notebook. A/B test with one notebook per version. Everyone old. Everyone new.
- **Same prompt, same reply.** Two shifts of a team that get the identical prompt share one reply. All four worlds therefore start from the same first day, and only their notebooks can pull them apart. This leaves at most 168 calls.
- **Teams.** Six: three staffed by Claude Haiku 5.5, three by Claude Sonnet 5.6. That makes 192 shifts.

## What we measure

Share of messages routed to the right team.

- **Launch effect**: everyone new minus everyone old.
- **A/B lift**: new agents minus old agents, inside one A/B world.
- **Error of a test**: its lift minus the launch effect.

The team is the unit. Intervals use the t distribution over six teams. The p value for the shared-notebook error comes from flipping its sign in every possible way across the six teams, so it cannot go below 0.031 (two-sided).

## Predictions

1. The A/B test with a shared notebook understates the launch effect.
2. The A/B test with separate notebooks lands within 10 points of the launch effect.
3. With a shared notebook, the lift is smaller on day 4 than on day 1.
4. The notebook alone tells you how wrong the test is. Take the share of the seven hidden routes that the shared notebook states correctly that morning (`notes.share_given_away`). Predicted lift for the day is the launch effect of that day times one minus that share. Averaged over teams, the prediction lands within 10 points of the measured lift on each day from 2 to 4.

A prediction that fails gets reported as failed. A reply that cannot be parsed is asked for once more, and if it fails again its shift is reported as missing.

## What the pilot cannot tell us

The calls go through a page on claude.ai, which adds its own fixed framing around each prompt. We cannot see that framing. Beyond that: one made-up job, one kind of upgrade, one memory design and two models from one company. It is sized to find a large effect and to price the full study.

## Changes after the first replies

- **30 December 2026, after day 3.** The note reader missed a way of writing that we had not thought of. One agent wrote "Per directory: Mill Street=peeling Cedar soles", and the reader paired each team with the wrong words. We fixed the reader and added that line to the tests. Predictions 1 to 3 do not use it. For prediction 4 we report both versions.
