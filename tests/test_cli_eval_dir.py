"""``--dir``: a scored directory other than eval/pipeline is checked by the same commands."""

import json
import shutil
from pathlib import Path

import pytest

from tailor.cli import main

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "eval" / "pipeline"
FILES = (
    "results.json",
    "halves.json",
    "citations.json",
    "judge-runs.json",
    "blind-sample.jsonl",
    "blind-sample-map.json",
    "blind-labels.jsonl",
    "blind-judgement-calls.md",
    "residual.json",
    "first-sample.jsonl",
    "first-sample-map.json",
    "first-labels.jsonl",
    "first-judgement-calls.md",
    "first-rewrites.json",
)
COMMANDS = ("pipeline", "judge-runs", "sample", "first-sample", "residual", "first-rewrites")


@pytest.fixture
def copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The committed scored files of eval/pipeline, copied to a directory of their own."""
    monkeypatch.chdir(ROOT)
    target = tmp_path / "model"
    target.mkdir()
    for name in FILES:
        shutil.copy(PIPELINE / name, target / name)
    return target


@pytest.mark.parametrize("command", COMMANDS)
def test_every_check_reads_its_files_from_the_directory_given(
    command: str, copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["eval", command, "--check", "--dir", str(copy)]) == 0, capsys.readouterr().err
    assert str(copy) in capsys.readouterr().out


def test_a_check_fails_on_an_edited_file_of_that_directory(
    copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    scored = json.loads((copy / "residual.json").read_text(encoding="utf-8"))
    scored["random"]["violations"] += 1
    (copy / "residual.json").write_text(json.dumps(scored), encoding="utf-8")
    assert main(["eval", "residual", "--check", "--dir", str(copy)]) == 1
    assert "violations" in capsys.readouterr().err


def test_an_option_given_wins_over_the_directory(
    copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (copy / "blind-sample-map.json").unlink()
    command = ["eval", "residual", "--check", "--dir", str(copy)]
    assert main([*command, "--map", str(PIPELINE / "blind-sample-map.json")]) == 0, (
        capsys.readouterr().err
    )


def test_without_dir_the_files_are_those_of_eval_pipeline(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ROOT)
    assert main(["eval", "residual", "--check"]) == 0, capsys.readouterr().err
    assert "eval/pipeline/residual.json" in capsys.readouterr().out


def test_the_job_descriptions_stay_shared_and_replay_reads_the_directorys_cassettes(
    copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    shutil.copytree(PIPELINE / "cassettes", copy / "cassettes")
    command = ["eval", "pipeline", "--replay", "--dir", str(copy)]
    assert main([*command, "--jd", "ios-engineer", "--replay-seed", "1"]) == 0, (
        capsys.readouterr().err
    )
    shutil.rmtree(copy / "cassettes")
    assert main([*command, "--jd", "ios-engineer", "--replay-seed", "1"]) == 1
    assert "no cassette" in capsys.readouterr().err
