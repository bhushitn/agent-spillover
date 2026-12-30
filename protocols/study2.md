# Protocol for Study 2

Written on 30 December 2026, before any model call of Study 2.

Study 1 tested an upgrade that is a list of answers. A list can be copied into a note, so it is the easiest kind of upgrade to leak. Study 2 asks whether the same thing happens when the upgrade is a better model.

## Question

A company tests a better model against the current one. Both versions have the same instructions and share a notebook. Does the control group still improve by reading what the better model writes down, and by how much does that shrink the measured lift?

## Setup

- **Job.** The refund desk of the same made-up shop. Nine parcels a shift. The agent works out how many dollars to pay back for each, from ten rules that are printed in the prompt. Every parcel has one right amount.
- **Upgrade.** The old agent is Claude Haiku 5.5, the new one is Claude Sonnet 5.6, both at low effort. They read exactly the same prompt.
- **Everything else as in Study 1.** Same four worlds, four days, two agents a day, up to three lines per agent in the notebook, same wording around the notebook. Shifts that put the same prompt to the same model share one reply.
- **Teams.** Twelve, which makes 384 shifts and at most 336 calls.

## How hard the parcels are

The comparison needs parcels that the old model often gets wrong and the new one mostly gets right. We cannot know in advance which ones those are, so we check first. There are three levels: the parcel alone, with one extra item, or with two extra items, one more that the customer keeps and a discount code. Both models work the same four piles at each level, with an empty notebook. That is 24 calls. These piles are not used again.

The study uses the level with the largest gap between the two models among the levels where the new model gets at least 75% right and the old one at least 25%. The gap must be at least 15 points. A tie goes to the easier level. The page that runs the study applies this rule by itself, and `src/spillover/difficulty.py` repeats it.

If no level qualifies, the study does not start. We then change one thing, write down what, and use up to 16 more calls for a second check. If that fails too, we stop and report that.

## What we measure

Share of parcels with exactly the right amount. The launch effect, the lift of each test and its error are defined as in Study 1. The team is the unit again. Intervals are 95% t intervals over twelve teams. The p value flips the sign of each team's error in all 4,096 ways.

## Predictions

1. The better model is worth at least 10 points in a full launch.
2. The test with a shared notebook falls short of the launch effect, by a smaller share than the 31% it lost in Study 1.
3. The test with separate notebooks lands within 7 points of the launch effect.

## How we will read the main result

The main result is the error of the test with a shared notebook.

- Its whole interval is below zero: the better model leaks.
- Its interval includes zero and stays within 10 points of it: no leak of a size that would change a decision.
- Anything else: the study cannot tell, and we say so.

Scripted agents show what twelve teams can detect if the old model gets 65% right and the new one 90% (`python -m spillover.planning`). The interval is then about 6 points wide on each side. A shortfall of 12 points was found in all of 50 simulated studies and one of 6 points in about half of them. With no leak at all, the interval stayed within 10 points of zero in 80% of them.

## Rules for the run

- A reply that cannot be read is stored and asked for once more. If that fails, the run pauses and asks again when it continues. We report how often this happened.
- Every shift counts. No team is dropped and none is added after the first result.
- A prediction that fails is reported as failed. Any change after the first call is listed below with its date.
- No difference between days, teams or kinds of parcel is part of the main result. If we report one, we call it exploratory.

## What this study cannot tell us

One made-up job, two models from one company, four days, and notes of three lines a day. Another pair of models, a longer week or a larger notebook could leak more or less.

## Changes after the first call

None so far.
