# Protocol for Study 2

Study 1 tested an upgrade that is a list of answers. A list can be copied into a note, so it is the easiest kind of upgrade to leak. Study 2 asks whether the same thing happens when the upgrade is a better model.

This file has two parts. The first was written before any model call of Study 2. The second is filled in after the difficulty check and before the main run, and the main run starts only once the file is public.

## Part 1: written on 30 December 2026, before any call

### Question

A company tests a better model against the current one. Both versions have the same instructions and share a notebook. Does the control group still improve by reading what the better model writes down, and by how much does that shrink the measured lift?

### Setup

- **Job.** The refund desk of the same made-up shop. Nine parcels a shift. The agent works out how many dollars to pay back for each, from ten rules that are printed in the prompt. Every parcel has one right amount.
- **Upgrade.** The old agent is Claude Haiku 5.5, the new one is Claude Sonnet 5.6, both at low effort. They read exactly the same prompt.
- **Everything else as in Study 1.** Same four worlds, four days, two agents a day, up to three lines per agent in the notebook, same wording around the notebook. Shifts that put the same prompt to the same model share one reply.
- **Teams.** Twelve, which makes 384 shifts and at most 336 calls.

### How hard the parcels are

The comparison needs parcels that the old model often gets wrong and the new one mostly gets right. We cannot know in advance which ones those are, so we check first. There are three levels: the parcel alone, with one extra item, or with two extra items, one more that the customer keeps and a discount code. Both models work the same four piles at each level, with an empty notebook. That is 24 calls. These piles are not used again.

We use the level with the largest gap between the two models among the levels where the new model gets at least 75% right and the old one at least 25%. The gap must be at least 15 points. A tie goes to the easier level. The rule is also in code, in `src/spillover/difficulty.py`.

If no level qualifies, we change one thing, write down what, and use up to 16 more calls for a second check. If that fails too, we stop and report that.

### What we measure

Share of parcels with exactly the right amount. The launch effect, the lift of each test and its error are defined as in Study 1, and the team is the unit again. The interval is a 95% t interval over twelve teams. The p value flips the sign of each team's error in all 4,096 ways.
