# Agent Spillover

**When AI agents share a notebook, an A/B test can miss a real improvement. In two studies it missed a third and then two thirds of the gain. Giving each version its own notebook brought the average back to within 4 points of the truth.**

[![Animated replay of one team over four days. The control agent gets 3 of 9 messages right on day 1 and 4 on day 2. On day 2 the other agent writes the directory into the shared notebook. The control agent then gets 9 of 9 on days 3 and 4.](docs/assets/replay.gif)](https://bhushitn.github.io/agent-spillover/)

*Study 1, team 5, one of two teams where the test ended up measuring no gain. The control agent never sees the directory itself, only what its colleague wrote in the shared notebook.* **[Open the interactive replay](https://bhushitn.github.io/agent-spillover/)** to step through all eighteen teams.

![Line chart by day for Study 2. The true effect of the better model stays between 11 and 18 points, and the test with separate notebooks between 14 and 21. The test with a shared notebook starts at 19 and reads zero from day 3.](docs/assets/study2/lift_by_day.png)

*Study 2: what a better model is worth, by day. Thin lines are single teams in the test with a shared notebook.*

## The question

An A/B test of AI agents compares a group that gets an upgrade with a group that does not. It assumes that the groups do not affect each other. Agents that keep shared notes break that assumption. This repository measures how much that distorts the result.

## The design

Both studies use the same design at the same fictional retailer of outdoor gear.

- **Agent team.** Two agents a day for four days. In an A/B test, one has the upgrade (treatment) and one does not (control). Each works through nine cases, and every case has one right answer.
- **Memory.** Agents can leave up to three lines a day in a notebook. They remember nothing else.
- **Four conditions, same cases.** Nobody has the upgrade, everybody has it, an A/B test with one shared notebook, and an A/B test with one notebook for each version.

The first two conditions give the true effect of a full launch, which a company cannot observe directly. Both tests are checked against it. The team is the unit of analysis. Intervals are 95% t intervals over teams, and p values come from exact sign-flip tests. All replies were collected on 30 December 2026.

## Study 1: the upgrade is a list

Agents send each customer message to one of eleven departments. Most departments have internal names, such as Foxglove for damaged deliveries. The upgrade is access to the company directory. Three teams ran on Claude Haiku 5.5 and three on Claude Sonnet 5.6.

| Six teams, 192 shifts | Gain in accuracy, points | 95% interval | Distance from the true effect |
| --- | --- | --- | --- |
| True effect of a full launch | 74.8 | 71.1 to 78.4 | |
| A/B test, one notebook per version | 71.8 | 67.1 to 76.4 | -3.0 (-9.4 to 3.3) |
| A/B test, one shared notebook | 51.4 | 35.0 to 67.7 | -23.4 (-40.4 to -6.3), p = 0.031 |

- **From treatment to control.** In two Sonnet teams the control agent asked for the missing information in its notes. The treatment agent wrote out the full directory the next day, and the test measured zero from day 3 on. A third Sonnet team left a similar request and no list followed, so this study does not show that asking causes the leak.
- **From control to treatment.** Agents with the directory made four mistakes in 864 messages. All four followed a rule that a control agent had made up.

The first direction does nearly all of the damage: 21.5 of the 23.4 points. The average also hides a split. Two teams lost more than 40 points, and the other four lost between 8 and 19.

## Study 2: the upgrade is a better model

A list fits in a note, so it is the easiest kind of upgrade to leak. Nobody can copy a better model into a note. But its colleagues can copy what it works out.

The control group runs on Claude Haiku 5.5 and the treatment group on Claude Sonnet 5.6, with the same prompt. Agents pay refunds. For most items the desk pays less than its written rule when two facts about the parcel come together. Nobody wrote these habits down, so agents have to work them out from past decisions. Each of the twelve teams has a desk with habits of its own.

| Twelve teams, 384 shifts | Gain in accuracy, points | 95% interval | Distance from the true effect |
| --- | --- | --- | --- |
| True effect of a full launch | 14.4 | 2.5 to 26.2 | |
| A/B test, one notebook per version | 18.1 | 0.0 to 36.2 | +3.7 (-3.9 to 11.3) |
| A/B test, one shared notebook | 5.1 | -0.1 to 10.3 | -9.3 (-17.7 to -0.8), p = 0.014 |

By the reading rule in the protocol, the better model leaks: the whole interval of the shared test's error is below zero.

![A notebook page after day 1. The control agent writes that no habit explains the decisions. The treatment agent lists the habits. The control agent then gets 9 of 9 right every day with the shared notebook, and 2, 0 and 3 with its own.](docs/assets/study2/first_evening.png)

*The desk with the largest effect. Lines are word for word.*

The rest of this section is exploratory.

- **One evening was enough.** After day 1 Sonnet's notes named 82 of the 84 habits, each with the right amount. Haiku's notes named 40. No agent had asked for them: these notes were written before any agent had read one. From day 2 on, control agents with the shared notebook got 99.7% right, against 86.9% when all their colleagues ran on Haiku.
- **The test then saw nothing.** From day 2 to day 4 it measured a gain of 0.3 points (-0.4 to 1.0). The better model was worth 13.1 (0.5 to 25.8). A company that read this as "no difference" and went back to the smaller model would lose the notes that made the smaller model look equal.
- **The effect is uneven.** In teams 3, 6 and 8 Haiku found none of the habits on day 1, and the better model was worth 33 to 61 points. In the other nine it was worth 0 to 8. The shared test fell short in nine of twelve teams. Without any one team the shortfall stays between 6 and 10 points and p at or below 0.03, but the interval then sometimes includes zero.
- **Separate notebooks have a cost.** In teams 3, 6 and 8 the separate test overstated the gain by 17 to 25 points. A likely reason is that its control group reads notes from one colleague a day instead of two and learns more slowly.

![Dot plot by team. In three teams the true effect is between 33 and 61 points and the shared test is far below it. In the other nine all three numbers lie between -8 and 11.](docs/assets/study2/by_team.png)

## Predictions

Each protocol was written before the calls it covers: [Study 1](protocols/study1.md), [Study 2](protocols/study2.md).

| Study | Prediction | Result |
| --- | --- | --- |
| 1 | A shared notebook understates the effect | Held: 23.4 points too low |
| 1 | Separate notebooks land within 10 points | Held: 3.0 points too low |
| 1 | The lift is smaller on day 4 than on day 1 | Held on average (72 to 37, p = 0.063) and in five of six teams |
| 1 | The notes alone predict each day's lift within 10 points | Failed as written on days 3 and 4 (off by 15 and 11). Held after a repair to the note reader (off by 8, 2 and 2 on days 2 to 4), which was made after seeing data |
| 2 | The better model is worth at least 10 points | Held: 14.4, with a wide interval |
| 2 | A shared notebook loses at least a fifth of that | Held: it lost 65% |
| 2 | Separate notebooks land within 10 points | Held: 3.7 points too high, though the interval reaches 11.3 |

How much the dates prove: Study 1's protocol was committed before its first call but published later. Study 2 changed once. In a first check both models got every answer right, so the job was replaced and two predictions with it, before any team had run. That version went public on GitHub while day 1 was running. Notebooks are empty on day 1, so nothing about the leak was known yet.

## Run it

```bash
pip install -e ".[dev]"
pytest --doctest-modules src tests

# Rebuild every number and chart from the recorded replies. No model needed.
spillover report --study 1 --log data/study1/replies.jsonl --out docs/assets
spillover report --study 2 --log data/study2/replies.jsonl --out docs/assets
python -m spillover.difficulty data/study2

# Try the design on scripted agents, then on live ones.
spillover simulate --study 1 --log /tmp/scripted.jsonl
pip install -e ".[live]" && spillover run --study 2 --teams 1 --log /tmp/live.jsonl
```

| Where | What |
| --- | --- |
| `src/spillover/routing.py` | Study 1's job: the shop, its departments and its messages |
| `src/spillover/habits.py` | Study 2's job: a refund desk with unwritten habits, and the search that proves each answer |
| `src/spillover/refunds.py` | Study 2's first job, with printed rules. Too easy, kept for the record |
| `src/spillover/studies.py` | What is fixed before a study runs: teams, seed, models |
| `src/spillover/design.py` | The four conditions and who sits where |
| `src/spillover/briefs.py` | The exact prompt, and how replies are read |
| `src/spillover/runner.py` | Plays the week, resumes and replays from a log |
| `src/spillover/notes.py` | Study 1 only: finds what the notebook gives away |
| `src/spillover/analysis.py` | Lifts, intervals and the sign-flip test |
| `src/spillover/difficulty.py`, `planning.py` | Study 2 only: the difficulty rule, and what twelve teams can detect |
| `protocols/` | What was planned and predicted before each study |
| `runner/` | The browser page that ran the studies |
| `docs/` | The interactive replay |

The tests plant a known effect in scripted agents and check that the analysis recovers it.

## Limits

One fictional company, two jobs, four days, two models from Anthropic. In both jobs the useful knowledge fits in three lines, and a job whose skill cannot be written down should leak less. Every agent was invited to write what would help whoever works there next, which encourages sharing. In Study 2 the size of the gain depends on a few desks, so 14 points is a rough figure. Agents given an identical prompt on the same model share one reply, so all conditions start from the same first day (Study 1: 192 shifts, 167 calls. Study 2: 384 shifts, 336 calls).

## Related work

- Tian Pan, [The Agent A/B Test Whose Variants Quietly Shared Long-Term Memory](https://tianpan.co/blog/2026-06-01-agent-ab-test-shared-long-term-memory) (June 2026), makes the argument without measuring it.
- Yang et al., [No Attacker Needed](https://arxiv.org/abs/2604.01350) (April 2026), measure how ordinary notes from one user mislead an agent that serves the next.
- [Experimentation Lab](https://github.com/bhushitn/experimentation-lab) shows the same problem, network interference, in simulation.

MIT license. Personal project, not affiliated with any employer.
