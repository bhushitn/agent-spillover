"""Command line: simulate a study, run it on live models, or rebuild its published report."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from spillover.backends import AnthropicBackend, Backend, ScriptedClerk, ScriptedRouter
from spillover.report import write_report
from spillover.runner import load_replies, run_plan, save_replies
from spillover.studies import LEVEL, STUDY_1, Study, study_2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spillover", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    simulate = commands.add_parser("simulate", help="scripted agents, no model needed")
    live = commands.add_parser("run", help="live agents through the Anthropic API")
    report = commands.add_parser("report", help="numbers and figures from a log")

    for command in (simulate, live, report):
        command.add_argument("--study", type=int, choices=(1, 2), required=True)
        command.add_argument("--level", type=int, default=LEVEL, help="Study 2: difficulty, 0 to 3")
        command.add_argument("--log", type=Path, required=True, help="JSON Lines file of replies")
    for command in (simulate, live):
        command.add_argument("--teams", type=int, nargs="+", help="default: all teams of the study")
    report.add_argument("--out", type=Path, required=True)
    return parser


def choose_study(args: argparse.Namespace) -> Study:
    return STUDY_1 if args.study == 1 else study_2(args.level)


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    study = choose_study(args)
    if args.command == "report":
        results = write_report(study, load_replies(args.log), args.out)
        for name, value in results["headline"].items():
            low, high = value["low"], value["high"]
            print(f"{name:13s} {value['mean']:6.1f}  [{low:6.1f}, {high:6.1f}]")
        return

    backend: Backend
    if args.command == "run":
        backend = AnthropicBackend(study.model_for, study.effort)
    else:
        backend = ScriptedRouter() if study.number == 1 else ScriptedClerk(tip_value=0.5)
    for team in args.teams or study.teams:
        save_replies(run_plan(study.plan(team), backend), args.log)
        print(f"team {team} done")


if __name__ == "__main__":
    main()
