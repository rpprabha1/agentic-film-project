"""CLI: orchestrate Stages 01-08 end to end, then write a director's summary.

    python src/run_pipeline.py --logline "..." [--from-stage N] [--to-stage M]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from ollama_client import OllamaClient, OllamaError
from pipeline import FIRST_STAGE, LAST_STAGE, STAGE_DEFS, build_args
from prompts import SYSTEM_PROMPT, build_user_prompt
from schema import SceneState

MAX_SUMMARY_ATTEMPTS = 3


class PipelineError(RuntimeError):
    pass


@dataclass
class StageResult:
    number: int
    dir_name: str
    success: bool
    elapsed_seconds: float
    error: str | None = None


def run_stage(stage_number: int, logline: str | None = None) -> StageResult:
    stage = STAGE_DEFS[stage_number]
    args = build_args(stage_number, logline=logline)

    start = time.monotonic()
    result = subprocess.run(
        [str(stage.venv_python), str(stage.script_path), *args],
        cwd=str(stage.stage_dir),
        capture_output=True,
        text=True,
    )
    elapsed = time.monotonic() - start

    if result.returncode != 0:
        return StageResult(stage_number, stage.dir_name, False, elapsed, error=result.stderr[-2000:])
    return StageResult(stage_number, stage.dir_name, True, elapsed)


def run_stages(from_stage: int, to_stage: int, logline: str | None = None) -> list[StageResult]:
    results = []
    for stage_number in range(from_stage, to_stage + 1):
        result = run_stage(stage_number, logline=logline)
        results.append(result)
        if not result.success:
            break
    return results


def build_summary_facts(scene_state: SceneState) -> str:
    lines = [
        f"- {len(scene_state.characters)} characters: "
        + ", ".join(f"{c.name} ({c.rig.archetype if c.rig else 'no rig'})" for c in scene_state.characters),
        f"- {len(scene_state.scenes)} scenes, {len(scene_state.shots)} shots total",
    ]
    for scene in scene_state.scenes:
        scene_shots = [s for s in scene_state.shots if s.scene_id == scene.id]
        presets = {s.lighting.preset for s in scene_shots if s.lighting}
        animations = {
            c.animation
            for s in scene_shots
            if s.performance
            for c in s.performance.characters
        }
        lines.append(
            f"- Scene {scene.id}: \"{scene.summary}\" -- lighting: {', '.join(presets) or 'n/a'}; "
            f"animation: {', '.join(animations) or 'n/a'}"
        )
    if scene_state.final_cut:
        lines.append(
            f"- Final cut: {scene_state.final_cut.duration_seconds:.1f}s at "
            f"{scene_state.final_cut.canvas_size[0]}x{scene_state.final_cut.canvas_size[1]}"
        )
    return "\n".join(lines)


def generate_director_summary(scene_state: SceneState, client: OllamaClient, max_attempts: int = MAX_SUMMARY_ATTEMPTS) -> str:
    facts = build_summary_facts(scene_state)
    prompt = build_user_prompt(scene_state.project.title, scene_state.project.logline, facts)

    last_error: Exception | None = None
    for _attempt in range(1, max_attempts + 1):
        try:
            return client.generate(prompt, system=SYSTEM_PROMPT).strip()
        except OllamaError as exc:
            last_error = exc

    raise PipelineError(f"Failed to generate director's summary after {max_attempts} attempts: {last_error}")


def render_pipeline_report(results: list[StageResult]) -> str:
    lines = ["# Pipeline Report", ""]
    for result in results:
        status = "OK" if result.success else "FAILED"
        lines.append(f"- Stage {result.number:02d} ({result.dir_name}): **{status}** ({result.elapsed_seconds:.1f}s)")
        if result.error:
            lines.append(f"  - Error: {result.error}")
    return "\n".join(lines)


def run(
    output_dir: Path,
    logline: str | None = None,
    from_stage: int = FIRST_STAGE,
    to_stage: int = LAST_STAGE,
    client: OllamaClient | None = None,
) -> list[StageResult]:
    client = client or OllamaClient()
    output_dir.mkdir(parents=True, exist_ok=True)

    results = run_stages(from_stage, to_stage, logline=logline)
    (output_dir / "pipeline_report.md").write_text(render_pipeline_report(results), encoding="utf-8")

    if not all(r.success for r in results):
        return results

    if to_stage == LAST_STAGE:
        final_state_path = STAGE_DEFS[LAST_STAGE].output_scene_state
        scene_state = SceneState.model_validate(json.loads(final_state_path.read_text(encoding="utf-8")))
        summary = generate_director_summary(scene_state, client)
        (output_dir / "director_summary.md").write_text(
            f"# Director's Summary — {scene_state.project.title}\n\n{summary}\n", encoding="utf-8"
        )

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Orchestrate Stages 01-08 and write a director's summary.")
    parser.add_argument("--logline", default=None, help="Story premise, forwarded to Stage 01 (required if Stage 1 is in range)")
    parser.add_argument("--from-stage", type=int, default=FIRST_STAGE)
    parser.add_argument("--to-stage", type=int, default=LAST_STAGE)
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--model", default=None, help="Ollama model name (overrides OLLAMA_MODEL env var)")
    args = parser.parse_args()

    client = OllamaClient(model=args.model)
    results = run(Path(args.output_dir), logline=args.logline, from_stage=args.from_stage, to_stage=args.to_stage, client=client)

    for result in results:
        print(f"Stage {result.number:02d} ({result.dir_name}): {'OK' if result.success else 'FAILED'} ({result.elapsed_seconds:.1f}s)")
        if result.error:
            print(result.error, file=sys.stderr)

    if not all(r.success for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
