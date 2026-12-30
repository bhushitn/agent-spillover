"""From an empty folder to a finished report, without a model."""

import json

from spillover.cli import main


def test_simulate_then_report(tmp_path, capsys):
    log, out = tmp_path / "log.jsonl", tmp_path / "assets"
    main(["simulate", "--teams", "1", "2", "3", "--log", str(log)])
    main(["report", "--log", str(log), "--out", str(out)])
    results = json.loads((out / "data" / "pilot.json").read_text())
    assert results["shifts"] == 96
    assert results["headline"]["shared_error"]["mean"] < -20
    assert len(list((out / "figures").glob("*.png"))) == 3
    assert "launch" in capsys.readouterr().out
