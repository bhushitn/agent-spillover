# Agent Spillover

**When AI agents share a notebook, an A/B test of an upgrade can miss half of its effect. In this pilot, a separate notebook for each version fixed it.**

![The effect of a launch and the test with separate notebooks stay above 70 points all week. The test with a shared notebook falls from 72 to 37.](docs/assets/figures/lift_by_day.png)

A fictional shop's agents route customer messages to eleven teams, most of them with names that only an insider understands. The upgrade under test gives an agent the internal directory. The same four days run in four parallel worlds with the same messages: nobody has the upgrade, everybody has it, and two A/B tests in between. The first two worlds give the answer that a real company never sees, the effect of a full launch. The tests can then be checked against it.

| Six teams, 192 shifts | Lift, points of accuracy | 95% interval | Distance from the launch effect |
| --- | --- | --- | --- |
| Full launch | 74.8 | 71.1 to 78.4 | |
| A/B test, one notebook per version | 71.8 | 67.1 to 76.4 | -3.0 (-9.4 to 3.3) |
| A/B test, one shared notebook | 51.4 | 35.0 to 67.7 | -23.4 (-40.4 to -6.3), p = 0.031 |

Three teams ran on Claude Haiku 5.5 and three on Claude Sonnet 5.6, on 30 December 2026. The team is the unit of analysis. The p value is an exact sign-flip test, and 0.031 is the lowest value six teams can give.

## What the agents did

- **They answered questions.** In two Sonnet teams an agent without the directory asked for it in the notebook. The upgraded agent wrote all of it down the next day, and the test read zero from then on. Upgraded agents with a notebook to themselves never recorded more than three of the seven hidden routes.
- **They picked up mistakes.** Upgraded agents routed 864 messages and got four wrong. All four came after a rule that the control group had made up.

## Predictions

Written in [PROTOCOL.md](PROTOCOL.md) and committed before the first model call.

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
spillover report --log data/pilot/replies.jsonl --out docs/assets

# Try the design on scripted agents, then on live ones.
spillover simulate --share-rate 0.5 --log /tmp/scripted.jsonl
pip install -e ".[live]" && spillover run --model claude-haiku-5-5 --log /tmp/live.jsonl
```

| Where | What |
| --- | --- |
| `src/spillover/world.py` | The shop, its teams and its messages |
| `src/spillover/design.py` | The four worlds and who sits where |
| `src/spillover/briefs.py` | The exact prompt, and how replies are read |
| `src/spillover/runner.py` | Plays the week, resumes and replays from a log |
| `src/spillover/notes.py` | Finds what the notebook gives away |
| `src/spillover/analysis.py` | Lifts, intervals and the sign-flip test |
| `runner/` | The browser page that ran the pilot |
| `docs/` | The interactive replay |

The tests plant a known effect in scripted agents and check that the analysis recovers it.

## Limits

One invented job, four days, two models from one company. The upgrade is a list, which fits in a note, so it leaks more easily than better reasoning would. Every agent was offered three lines in the notebook each day. The calls went through a page on claude.ai, which adds framing of its own around each prompt.

## Related work

- Tian Pan, [The Agent A/B Test Whose Variants Quietly Shared Long-Term Memory](https://tianpan.co/blog/2026-06-01-agent-ab-test-shared-long-term-memory) (June 2026), makes the argument without measuring it.
- Yang et al., [No Attacker Needed](https://arxiv.org/abs/2604.01350) (April 2026), measure how ordinary notes from one user mislead an agent that serves the next.
- [Experimentation Lab](https://github.com/bhushitn/experimentation-lab) shows the same problem, network interference, in simulation.

MIT license. Personal project, not affiliated with any employer.
