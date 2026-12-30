"""Command line: simulate a team, run one on a live model, or rebuild the published report."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from spillover.backends import AnthropicBackend, Backend, ScriptedBackend
from spillover.design import make_plan
from spillover.report import write_report
from spillover.runner import load_replies, run_plan, save_replies


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spillover", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    simulate = commands.add_parser("simulate", help="scripted agents, no model needed")
    simulate.add_argument("--share-rate", type=float, default=1.0)
    simulate.add_argument("--guess-rate", type=float, default=0.1)

    live = commands.add_parser("run", help="live agents through the Anthropic API")
    live.add_argument("--model", required=True)

    for command in (simulate, live):
        command.add_argument("--teams", type=int, nargs="+", default=[1, 2, 3, 4, 5, 6])
        command.add_argument("--log", type=Path, required=True, help="JSON Lines file to append to")

    report = commands.add_parser("report", help="numbers and figures from a log")
    report.add_argument("--log", type=Path, required=True)
    report.add_argument("--out", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.command == "report":
        results = write_report(load_replies(args.log), args.out)
        for name, value in results["headline"].items():
            low, high = value["low"], value["high"]
            print(f"{name:13s} {value['mean']:6.1f}  [{low:6.1f}, {high:6.1f}]")
        return

    backend: Backend
    if args.command == "simulate":
        backend = ScriptedBackend(share_rate=args.share_rate, guess_rate=args.guess_rate)
    else:
        backend = AnthropicBackend(model=args.model)
    for team in args.teams:
        save_replies(run_plan(make_plan(team), backend), args.log)
        print(f"team {team} done")


if __name__ == "__main__":
    main()
