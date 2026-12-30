# Protocol for Study 2

Written on 30 December 2026, before any model call of Study 2.

**The job and two of the predictions were replaced after the first difficulty check, before any team was run. See Change 1 at the end. The sections up to there are the original text.**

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

### Change 1: a new job. 30 December 2026, after the first difficulty check, before the second

**What happened.** Both models got all 108 parcels right, at every level. There was no gap, so the rule picked no level and the study did not start. The parcels were too easy: every rule was printed in the prompt, and both models can follow ten printed rules. The replies are in `data/study2/check1.jsonl`, and `python -m spillover.difficulty data/study2` scores them. No team was run, so nothing is known yet about the leak.

**What we change.** One thing, the job. It is a large change. It is still the refund desk of the same shop, with nine parcels a shift and one right amount for each. The rules that matter are no longer printed. The written rule is two lines long: an unused item gets back the full price, a used item half. For seven of the eight items the desk also has a habit that takes off a fixed amount or a percentage when certain facts come together. The prompt shows past decisions that follow these habits, and the agent has to work them out. The code is in `src/spillover/habits.py`.

This also asks the question better. Nobody can copy a better model into a note. Anybody can copy what it worked out.

**How we know that each parcel has one right answer.** The prompt says that the simplest habit that fits the past decisions is the right one. A pile is used only if every simplest rule that fits gives the same amount for each parcel. A second solver, written separately, reads only the prompt and must agree (`tests/test_habits.py`). The written rule alone gets two of nine parcels right.

**Desks.** Each of the twelve teams works at a desk with its own habits, drawn at random, so a result cannot hang on one set of habits.

**Second difficulty check.** Four levels: a habit depends on one fact, on two facts, on one fact and a limit on price or day, or on two facts and a limit. Two piles per level and both models, which makes the 16 calls that were left. The rule for picking a level stays as it was. If no level fits, we stop and report that.

**Predictions.** The first stays. The second and third are replaced, because they were made for a job in which notes could only repeat printed rules.

1. The better model is worth at least 10 points in a full launch.
2. The test with a shared notebook falls short by at least a fifth of the launch effect. (Before: by a smaller share than 31%.)
3. The test with separate notebooks lands within 10 points of the launch effect. (Before: 7.) Separate notebooks also halve the number of colleagues that an agent can learn from, which may matter more in this job.

**What stays.** Models, effort, worlds, days, teams, notebook wording, measures, the way we read the main result, and the rules for the run. The planning simulation gives nearly the same precision on the new desk: intervals about 6 points wide on each side, a shortfall of 11 points found in 48 of 50 simulated studies, one of 6 points in about half. With no leak, the interval stayed within 10 points of zero in 70% of them.

### Note on timing. 30 December 2026, after the run

The second check picked the level "two facts". Haiku 5.5 got 50% right and Sonnet 5.6 100%, 18 parcels each.

This version of the protocol was committed before the second check. It went public on GitHub while day 1 was running, later than planned. Day 2 started after that. On day 1 every notebook is empty and both A/B tests are the same by design, so no result about the leak existed when the text went public. The size of the gain (prediction 1) was partly visible in the check.

All 384 shifts were saved. No reply was unreadable and none was asked for twice.
