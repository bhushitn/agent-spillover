"""From an empty folder to a finished report, without a model."""

import json

from spillover.cli import main


def test_simulate_then_report(tmp_path, capsys):
    log, out = tmp_path / "log.jsonl", tmp_path / "assets"
    main(["simulate", "--study", "1", "--teams", "3", "4", "5", "--log", str(log)])
    main(["report", "--study", "1", "--log", str(log), "--out", str(out)])
    results = json.loads((out / "study1" / "results.json").read_text())
    assert results["shifts"] == 96
    assert results["headline"]["shared_error"]["mean"] < -20
    assert len(list((out / "study1").glob("*.png"))) == 4
    assert "launch" in capsys.readouterr().out


def test_the_second_study_goes_the_same_way(tmp_path):
    log, out = tmp_path / "log.jsonl", tmp_path / "assets"
    main(["simulate", "--study", "2", "--teams", "1", "2", "3", "--log", str(log)])
    main(["report", "--study", "2", "--log", str(log), "--out", str(out)])
    results = json.loads((out / "study2" / "results.json").read_text())
    assert results["upgrade"] == "a better model"
    assert {"after_day_one", "without_one_team", "habits_named"} <= results.keys()
    assert (out / "study2" / "lift_by_day.png").exists()
