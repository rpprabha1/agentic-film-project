import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import pipeline
from pipeline import StageDef
from run_pipeline import (
    PipelineError,
    build_summary_facts,
    generate_director_summary,
    render_pipeline_report,
    run,
    run_stage,
    run_stages,
)
from ollama_client import OllamaError
from schema import SceneState

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "scene_state.json"


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def generate(self, prompt, system=None, format_json=False):
        self.calls.append(prompt)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def load_fixture_state() -> SceneState:
    return SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))


def make_completed_process(returncode, stderr=""):
    result = subprocess.CompletedProcess(args=[], returncode=returncode)
    result.stderr = stderr
    result.stdout = ""
    return result


@patch("run_pipeline.subprocess.run")
def test_run_stage_success(mock_run):
    mock_run.return_value = make_completed_process(0)
    result = run_stage(2)
    assert result.success is True
    assert result.number == 2


@patch("run_pipeline.subprocess.run")
def test_run_stage_failure_captures_stderr(mock_run):
    mock_run.return_value = make_completed_process(1, stderr="boom")
    result = run_stage(2)
    assert result.success is False
    assert "boom" in result.error


@patch("run_pipeline.subprocess.run")
def test_run_stages_stops_on_first_failure(mock_run):
    mock_run.side_effect = [
        make_completed_process(0),
        make_completed_process(1, stderr="stage 2 broke"),
        make_completed_process(0),
    ]
    results = run_stages(1, 3, logline="A test premise.")
    assert len(results) == 2  # never reaches stage 3
    assert results[0].success is True
    assert results[1].success is False


def test_build_summary_facts_contains_key_info():
    state = load_fixture_state()
    facts = build_summary_facts(state)
    assert "Testy" in facts
    assert "bird" in facts
    assert "golden_hour" in facts
    assert "flap_wings" in facts
    assert "12.5" in facts


def test_generate_director_summary_succeeds_first_try():
    state = load_fixture_state()
    client = FakeClient(["A charming little film about a brave bird."])
    summary = generate_director_summary(state, client, max_attempts=3)
    assert "brave bird" in summary


def test_generate_director_summary_retries_on_ollama_error():
    state = load_fixture_state()
    client = FakeClient([OllamaError("connection refused"), "Recovered summary."])
    summary = generate_director_summary(state, client, max_attempts=3)
    assert summary == "Recovered summary."


def test_generate_director_summary_exhausts_attempts_raises():
    state = load_fixture_state()
    client = FakeClient([OllamaError("a"), OllamaError("b"), OllamaError("c")])
    try:
        generate_director_summary(state, client, max_attempts=3)
        assert False, "expected PipelineError"
    except PipelineError:
        pass


def test_render_pipeline_report_shows_status():
    from run_pipeline import StageResult

    results = [
        StageResult(1, "01-script-story", True, 1.2),
        StageResult(2, "02-character-design", False, 0.5, error="ollama down"),
    ]
    report = render_pipeline_report(results)
    assert "Stage 01" in report
    assert "OK" in report
    assert "FAILED" in report
    assert "ollama down" in report


@patch("run_pipeline.subprocess.run")
def test_run_writes_director_summary_when_full_pipeline_succeeds(mock_run, tmp_path, monkeypatch):
    # Point Stage 8's stage_dir at a tmp fixture instead of the real repo path.
    fake_stage8_dir = tmp_path / "fake_stage_08"
    (fake_stage8_dir / "outputs").mkdir(parents=True)
    shutil.copy(FIXTURE_PATH, fake_stage8_dir / "outputs" / "scene_state.json")
    fake_stage_def = StageDef(8, "fake_stage_08", "build_final_cut.py")
    monkeypatch.setattr(pipeline, "STAGE_DEFS", {**pipeline.STAGE_DEFS, 8: fake_stage_def})
    monkeypatch.setattr("run_pipeline.STAGE_DEFS", pipeline.STAGE_DEFS)
    monkeypatch.setattr("pipeline.STAGES_DIR", tmp_path)

    mock_run.return_value = make_completed_process(0)
    client = FakeClient(["A short test summary."])
    output_dir = tmp_path / "outputs"

    results = run(output_dir, logline="A test premise.", from_stage=1, to_stage=8, client=client)

    assert all(r.success for r in results)
    assert (output_dir / "pipeline_report.md").exists()
    assert (output_dir / "director_summary.md").exists()
    assert "A short test summary." in (output_dir / "director_summary.md").read_text(encoding="utf-8")


@patch("run_pipeline.subprocess.run")
def test_run_skips_summary_when_a_stage_fails(mock_run, tmp_path):
    mock_run.side_effect = [make_completed_process(0), make_completed_process(1, stderr="broke")]
    client = FakeClient([])  # should never be called
    output_dir = tmp_path / "outputs"

    results = run(output_dir, logline="A test premise.", from_stage=1, to_stage=2, client=client)

    assert not all(r.success for r in results)
    assert not (output_dir / "director_summary.md").exists()
    assert client.calls == []
