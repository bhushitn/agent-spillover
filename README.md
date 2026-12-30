# Agent Spillover

**When AI agents share a notebook, an A/B test can miss much of a real improvement. In our first study it missed about a third. Giving each version its own notebook closed most of the gap.**

![Line chart by day. The true effect and the test with separate notebooks stay above 70 points. The test with a shared notebook falls from 72 to 37.](docs/assets/study1/lift_by_day.png)

## The question

An A/B test of AI agents compares a group that gets an upgrade with a group that does not. It assumes that the groups do not affect each other. Agents that keep shared notes break that assumption. This repository measures how much that distorts the result.

## The setup

- **Task.** Customer service agents at a fictional retailer of outdoor gear send each message to one of eleven departments. Most departments have internal names, such as Foxglove for damaged deliveries. The code and prompts call departments "teams".
- **Upgrade.** Access to the company directory, which says what each department handles. The model stays the same.
- **Agent team.** Two agents a day for four days. In an A/B test, one has the directory (treatment) and one does not (control).
- **Memory.** Agents can leave up to three lines a day in a notebook. They remember nothing else.
- **Four conditions, same messages.** Nobody has the directory, everybody has it, an A/B test with one shared notebook, and an A/B test with one notebook for each version.

The first two conditions give the true effect of a full launch, which a company cannot observe directly. Both tests are checked against it.

## Results

| Six teams, 192 shifts | Gain in accuracy, points | 95% interval | Distance from the true effect |
| --- | --- | --- | --- |
| True effect of a full launch | 74.8 | 71.1 to 78.4 | |
| A/B test, one notebook per version | 71.8 | 67.1 to 76.4 | -3.0 (-9.4 to 3.3) |
| A/B test, one shared notebook | 51.4 | 35.0 to 67.7 | -23.4 (-40.4 to -6.3), p = 0.031 |

Three teams ran on Claude Haiku 5.5 and three on Claude Sonnet 5.6, on 30 December 2026. The team is the unit of analysis. The p value is an exact sign-flip test, and 0.031 is the lowest value six teams can give.

## Why it happens

- **From treatment to control.** In two Sonnet teams the control agent asked for the missing information in its notes. The treatment agent wrote out the full directory the next day, and the test measured zero from day 3 on. When every reader of a notebook already had the directory, agents recorded at most three of its seven non-obvious entries. A third Sonnet team left a similar request and no list followed, so this study does not show that asking causes the leak.
- **From control to treatment.** Agents with the directory made four mistakes in 864 messages. All four followed a rule that a control agent had made up.

The first direction does nearly all of the damage: 21.5 of the 23.4 points come from control agents doing better, and 1.9 from treatment agents doing worse. The average also hides a split. Two teams lost more than 40 points, and the other four lost between 8 and 19.

## Predictions

Written in [protocols/study1.md](protocols/study1.md) and committed before the first model call. The commit dates come from a local repository that was published later, so they are a record and not proof.

| Prediction | Result |
| --- | --- |
| A shared notebook understates the effect | Held: 23.4 points too low |
| Separate notebooks land within 10 points | Held: 3.0 points too low |
| The lift is smaller on day 4 than on day 1 | Held on average (72 to 37, p = 0.063) and in five of six teams |
| The notes alone predict each day's lift within 10 points | Failed as written on days 3 and 4 (off by 15 and 11). Held after a repair to the note reader (off by 8, 2 and 2 on days 2 to 4), which was made after seeing data |

## Run it

```bash
pip install -e ".[dev]"
pytest --doctest-modules src tests

# Rebuild every number and chart from the recorded replies. No model needed.
spillover report --study 1 --log data/study1/replies.jsonl --out docs/assets

# Try the design on scripted agents, then on live ones.
spillover simulate --study 1 --log /tmp/scripted.jsonl
pip install -e ".[live]" && spillover run --study 1 --teams 1 --log /tmp/live.jsonl
```

| Where | What |
| --- | --- |
| `src/spillover/routing.py` | Study 1's job: the shop, its teams and its messages |
| `src/spillover/habits.py` | Study 2's job: a refund desk with unwritten habits, and the search that proves each answer |
| `src/spillover/refunds.py` | Study 2's first job, with printed rules. Too easy, kept for the record |
| `src/spillover/studies.py` | What is fixed before a study runs: teams, seed, models |
| `src/spillover/design.py` | The four worlds and who sits where |
| `src/spillover/briefs.py` | The exact prompt, and how replies are read |
| `src/spillover/runner.py` | Plays the week, resumes and replays from a log |
| `src/spillover/notes.py` | Study 1 only: finds what the notebook gives away |
| `src/spillover/analysis.py` | Lifts, intervals and the sign-flip test |
| `src/spillover/difficulty.py`, `planning.py` | Study 2 only: the difficulty rule, and what twelve teams can detect |
| `protocols/` | What was planned and predicted before each study |
| `runner/` | The browser page that ran the studies |
| `docs/` | The interactive replay |

The tests plant a known effect in scripted agents and check that the analysis recovers it.

## Study 2: a better model

Study 1's upgrade is a list, and a list fits in a note. Nobody can copy a better model into a note, but its colleagues can copy what it works out. Study 2 asks whether that is enough to spoil the test. The control group runs on Claude Haiku 5.5 and the treatment group on Claude Sonnet 5.6, with the same prompt.

The first version of the task was too easy: in a check before the study, both models got every answer right, so there was no gain to measure. The second version replaces printed rules with habits that agents have to work out from past decisions. The plan, the predictions and every change are in [protocols/study2.md](protocols/study2.md). The study itself has not run yet.

## Limits

One fictional company, four days, two models from Anthropic. The upgrade is a list, which fits in a note, so it leaks more easily than better reasoning would. Every agent was offered three lines in the notebook each day and invited to write what would help whoever works there next, which encourages sharing. Agents given an identical prompt share one reply, so the four conditions start from the same first day (192 shifts, 167 calls).

## Related work

- Tian Pan, [The Agent A/B Test Whose Variants Quietly Shared Long-Term Memory](https://tianpan.co/blog/2026-06-01-agent-ab-test-shared-long-term-memory) (June 2026), makes the argument without measuring it.
- Yang et al., [No Attacker Needed](https://arxiv.org/abs/2604.01350) (April 2026), measure how ordinary notes from one user mislead an agent that serves the next.
- [Experimentation Lab](https://github.com/bhushitn/experimentation-lab) shows the same problem, network interference, in simulation.

MIT license. Personal project, not affiliated with any employer.
