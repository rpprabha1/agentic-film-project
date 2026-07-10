"""CLI: scene_state.json -> per-shot color-graded frames + updated scene_state.json.

    python src/build_lighting.py --input <path> --output-dir outputs
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from grading import LIGHTING_PRESETS, apply_lighting
from ollama_client import OllamaClient, OllamaError
from PIL import Image
from prompts import SYSTEM_PROMPT, build_user_prompt
from schema import Location, Scene, SceneState, Shot, ShotLighting

MAX_ATTEMPTS = 5


class DesignError(RuntimeError):
    pass


def extract_json(text: str) -> str:
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fenced:
        return fenced.group(1)

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise DesignError(f"No JSON object found in model output: {text!r}")
    return text[start : end + 1]


def parse_preset_choice(raw_text: str) -> str:
    json_text = extract_json(raw_text)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise DesignError(f"Model output was not valid JSON: {exc}") from exc

    preset = data.get("preset")
    if preset not in LIGHTING_PRESETS:
        raise DesignError(f"Unknown preset {preset!r}, expected one of {list(LIGHTING_PRESETS)}")
    return preset


def classify_scene_lighting(
    scene: Scene, location: Location, client: OllamaClient, max_attempts: int = MAX_ATTEMPTS
) -> str:
    if not location.environment:
        raise DesignError(f"Location {location.id!r} has no environment (Stage 03 must run first)")

    user_prompt = build_user_prompt(scene.summary, location.environment.archetype, location.environment.is_festive)
    last_error: Exception | None = None

    for _attempt in range(1, max_attempts + 1):
        prompt = user_prompt
        if last_error is not None:
            prompt += (
                f"\n\nYour previous attempt failed with this error, fix it and "
                f"return ONLY corrected JSON: {last_error}"
            )
        try:
            raw = client.generate(prompt, system=SYSTEM_PROMPT)
            return parse_preset_choice(raw)
        except (DesignError, OllamaError) as exc:
            last_error = exc

    raise DesignError(f"Failed to classify lighting for scene {scene.id!r} after {max_attempts} attempts: {last_error}")


def build_shot_lighting(shot: Shot, preset: str, performance_assets_dir: Path, output_dir: Path) -> ShotLighting:
    if not shot.performance:
        raise DesignError(f"Shot {shot.id!r} has no performance (Stage 05 must run first)")

    shot_dir = output_dir / "shots" / shot.id / "lighting"
    shot_dir.mkdir(parents=True, exist_ok=True)
    preset_params = LIGHTING_PRESETS[preset]

    frame_paths = []
    graded_frames = []
    for i, source_frame_path in enumerate(shot.performance.frame_paths):
        source_image = Image.open(performance_assets_dir / source_frame_path)
        graded = apply_lighting(source_image, preset_params)
        frame_path = shot_dir / f"frame_{i}.png"
        graded.save(frame_path)
        frame_paths.append(str(frame_path.as_posix()))
        graded_frames.append(graded)

    gif_path = shot_dir / "lighting.gif"
    graded_frames[0].save(gif_path, save_all=True, append_images=graded_frames[1:], duration=120, loop=0)

    return ShotLighting(preset=preset, frame_paths=frame_paths, gif_path=str(gif_path.as_posix()))


def render_lighting_md(scene_state: SceneState) -> str:
    lines = [f"# Lighting — {scene_state.project.title}", ""]
    for scene in scene_state.scenes:
        scene_shots = [s for s in scene_state.shots if s.scene_id == scene.id]
        preset = scene_shots[0].lighting.preset if scene_shots and scene_shots[0].lighting else "(none)"
        lines.append(f"## Scene: {scene.id} — preset: **{preset}**")
        for shot in sorted(scene_shots, key=lambda s: s.order):
            if shot.lighting:
                lines.append(f"- **{shot.id}**: [{shot.lighting.gif_path}]({shot.lighting.gif_path})")
        lines.append("")
    return "\n".join(lines)


def run(
    input_path: Path, output_dir: Path, performance_assets_dir: Path, client: OllamaClient | None = None
) -> SceneState:
    client = client or OllamaClient()
    scene_state = SceneState.model_validate(json.loads(input_path.read_text(encoding="utf-8")))
    locations_by_id = {loc.id: loc for loc in scene_state.locations}

    output_dir.mkdir(parents=True, exist_ok=True)

    updated_shots: list[Shot] = []
    for scene in scene_state.scenes:
        location = locations_by_id[scene.location_id]
        preset = classify_scene_lighting(scene, location, client)

        scene_shots = [s for s in scene_state.shots if s.scene_id == scene.id]
        for shot in scene_shots:
            lighting = build_shot_lighting(shot, preset, performance_assets_dir, output_dir)
            updated_shots.append(shot.model_copy(update={"lighting": lighting}))

    scene_state = scene_state.model_copy(update={"shots": updated_shots})

    (output_dir / "scene_state.json").write_text(
        json.dumps(scene_state.model_dump(), indent=2), encoding="utf-8"
    )
    (output_dir / "lighting.md").write_text(render_lighting_md(scene_state), encoding="utf-8")
    return scene_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply a lighting/color-grade pass from a scene_state.json.")
    parser.add_argument("--input", required=True, help="Path to an input scene_state.json")
    parser.add_argument("--output-dir", default="outputs", help="Directory to write outputs into")
    parser.add_argument(
        "--performance-assets-dir",
        default=None,
        help="Stage 05 root (for performance.frame_paths). Defaults to --input's grandparent directory "
        "(correct here since --input IS Stage 05's own output file).",
    )
    parser.add_argument("--model", default=None, help="Ollama model name (overrides OLLAMA_MODEL env var)")
    args = parser.parse_args()

    input_path = Path(args.input)
    performance_assets_dir = Path(args.performance_assets_dir) if args.performance_assets_dir else input_path.resolve().parent.parent

    client = OllamaClient(model=args.model)
    try:
        run(input_path, Path(args.output_dir), performance_assets_dir, client=client)
    except (DesignError, OllamaError) as exc:
        print(f"Lighting generation failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote {args.output_dir}/scene_state.json, {args.output_dir}/lighting.md, and {args.output_dir}/shots/")


if __name__ == "__main__":
    main()
