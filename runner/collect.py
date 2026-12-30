"""Turn the replies that the runner page stored into the log that the package reads.

Usage: python runner/collect.py exported.jsonl data/pilot/replies.jsonl

Fails if a stored prompt differs from the one Python would have sent, so the log can only hold
answers to the questions in this repository.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from spillover.briefs import render_brief
from spillover.report import plans_in
from spillover.runner import Reply, next_shifts, save_replies


def main(source: Path, target: Path) -> None:
    lines = source.read_text(encoding="utf-8").splitlines()
    stored = {}
    for line in lines:
        if line.startswith("{") and "shift_id" in line:
            document = json.loads(line)
            stored[document["id"]] = document["data"]
    found = [Reply(row["model"], key, row["raw"]) for key, row in stored.items()]

    ordered: list[Reply] = []
    for plan in plans_in(found):
        replies: list[Reply] = []
        while batch := next_shifts(plan, replies):
            ready = [(shift, book) for shift, book in batch if shift.shift_id in stored]
            for shift, book in ready:
                row = stored[shift.shift_id]
                if row["brief"] != render_brief(shift, book):
                    raise SystemExit(f"{shift.shift_id} answered a different prompt")
                replies.append(Reply(row["model"], shift.shift_id, row["raw"]))
            if len(ready) < len(batch):
                break
        ordered += replies

    target.unlink(missing_ok=True)
    save_replies(ordered, target)
    calls = len({row["shared_with"] for row in stored.values()})
    repeats = sum(row["attempts"] > 1 for row in stored.values())
    print(f"{len(ordered)} of {len(stored)} replies saved, {calls} calls, {repeats} asked twice")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
