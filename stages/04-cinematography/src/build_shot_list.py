"""CLI: scene_state.json -> shot list + camera framing previews + updated scene_state.json.

    python src/build_shot_list.py --input <path> --output-dir outputs
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from camera import compute_camera_rect, placeholder_mark, render_shot_images
from ollama_client import OllamaClient, OllamaError
from prompts import SYSTEM_PROMPT, build_user_prompt
from schema import CameraRect, DialogueLine, Location, Scene, SceneState, Shot

MAX_ATTEMPTS = 8
VALID_SHOT_TYPES = {"wide", "medium", "close_up"}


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


def characters_in_scene(scene: Scene) -> list[str]:
    seen = []
    for beat in scene.beats:
        if isinstance(beat, DialogueLine) and beat.character_id not in seen:
            seen.append(beat.character_id)
    return seen


def build_beats_description(scene: Scene) -> str:
    lines = []
    for i, beat in enumerate(scene.beats):
        if isinstance(beat, DialogueLine):
            lines.append(f"{i}: [dialogue] {beat.character_id}: {beat.line}")
        else:
            lines.append(f"{i}: [action] {beat.description}")
    return "\n".join(lines)


def parse_shot_breakdown(raw_text: str, num_beats: int, valid_character_ids: list[str]) -> list[dict]:
    json_text = extract_json(raw_text)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise DesignError(f"Model output was not valid JSON: {exc}") from exc

    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise DesignError(f"Expected a non-empty 'shots' list, got {shots!r}")

    expected_next_start = 0
    for shot in shots:
        shot_type = shot.get("shot_type")
        focus_id = shot.get("focus_character_id")
        if isinstance(focus_id, str):
            focus_id = focus_id.strip()
        beat_start = shot.get("beat_start")
        beat_end = shot.get("beat_end")

        if shot_type not in VALID_SHOT_TYPES:
            raise DesignError(f"Unknown shot_type {shot_type!r}, expected one of {VALID_SHOT_TYPES}")
        if shot_type != "wide" and focus_id not in valid_character_ids:
            raise DesignError(f"shot_type {shot_type!r} needs a valid focus_character_id, got {focus_id!r}")
        if not isinstance(beat_start, int) or not isinstance(beat_end, int):
            raise DesignError(f"beat_start/beat_end must be integers, got {beat_start!r}/{beat_end!r}")
        if beat_start != expected_next_start or beat_end < beat_start or beat_end >= num_beats:
            raise DesignError(
                f"Shots must cover beats 0..{num_beats - 1} in order with no gaps/overlaps; "
                f"expected beat_start={expected_next_start}, got {beat_start}-{beat_end}"
            )
        expected_next_start = beat_end + 1

    if expected_next_start != num_beats:
        raise DesignError(f"Shots must cover all {num_beats} beats; last covered beat was {expected_next_start - 1}")

    return shots


def classify_scene_shots(
    scene: Scene, character_ids: list[str], client: OllamaClient, max_attempts: int = MAX_ATTEMPTS
) -> list[dict]:
    num_beats = len(scene.beats)
    user_prompt = build_user_prompt(scene.summary, build_beats_description(scene), num_beats, character_ids)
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
            return parse_shot_breakdown(raw, num_beats, character_ids)
        except (DesignError, OllamaError) as exc:
            last_error = exc

    raise DesignError(f"Failed to build a shot list for scene {scene.id!r} after {max_attempts} attempts: {last_error}")


def build_shots_for_scene(
    scene: Scene, character_ids: list[str], breakdown: list[dict], location: Location, output_dir: Path, base_dir: Path
) -> list[Shot]:
    if not location.environment:
        raise DesignError(f"Location {location.id!r} has no environment (Stage 03 must run first)")
    # Paths embedded in scene_state.json (e.g. environment.preview_path) are
    # relative to the producing stage's own root, not to this stage's cwd --
    # see the "Path convention" note in shared/scene_state_schema/README.md.
    background_path = str((base_dir / location.environment.preview_path).resolve())

    shots = []
    for order, entry in enumerate(breakdown):
        focus_id = entry.get("focus_character_id")
        if focus_id is not None and focus_id in character_ids:
            mark = placeholder_mark(character_ids.index(focus_id), len(character_ids))
        else:
            mark = None

        camera_rect: CameraRect = compute_camera_rect(entry["shot_type"], mark)

        shot_id = f"{scene.id}_shot{order}"
        shot_dir = output_dir / "shots" / shot_id
        shot_dir.mkdir(parents=True, exist_ok=True)
        preview_path = shot_dir / "preview.png"
        crop_path = shot_dir / "crop.png"
        render_shot_images(background_path, camera_rect, str(preview_path.as_posix()), str(crop_path.as_posix()))

        num_beats_covered = entry["beat_end"] - entry["beat_start"] + 1
        duration_hint = max(1.5, num_beats_covered * 2.0)

        shots.append(
            Shot(
                id=shot_id,
                scene_id=scene.id,
                order=order,
                shot_type=entry["shot_type"],
                focus_character_id=focus_id,
                beat_start=entry["beat_start"],
                beat_end=entry["beat_end"],
                duration_hint_seconds=duration_hint,
                camera_rect=camera_rect,
                preview_path=str(preview_path.as_posix()),
                crop_path=str(crop_path.as_posix()),
            )
        )
    return shots


def render_shot_list_md(scene_state: SceneState) -> str:
    lines = [f"# Shot List — {scene_state.project.title}", ""]
    shots_by_scene: dict[str, list[Shot]] = {}
    for shot in scene_state.shots:
        shots_by_scene.setdefault(shot.scene_id, []).append(shot)

    for scene in scene_state.scenes:
        lines.append(f"## Scene: {scene.id}")
        lines.append(f"*{scene.summary}*")
        lines.append("")
        for shot in sorted(shots_by_scene.get(scene.id, []), key=lambda s: s.order):
            focus = shot.focus_character_id or "(none)"
            lines.append(
                f"- **{shot.id}** — {shot.shot_type}, focus: {focus}, "
                f"beats {shot.beat_start}-{shot.beat_end}, ~{shot.duration_hint_seconds}s"
            )
            lines.append(f"  - Preview: [{shot.preview_path}]({shot.preview_path})")
            lines.append(f"  - Crop: [{shot.crop_path}]({shot.crop_path})")
        lines.append("")
    return "\n".join(lines)


def run(
    input_path: Path, output_dir: Path, client: OllamaClient | None = None, base_dir: Path | None = None
) -> SceneState:
    client = client or OllamaClient()
    base_dir = base_dir or input_path.parent
    scene_state = SceneState.model_validate(json.loads(input_path.read_text(encoding="utf-8")))
    locations_by_id = {loc.id: loc for loc in scene_state.locations}

    output_dir.mkdir(parents=True, exist_ok=True)

    all_shots: list[Shot] = []
    for scene in scene_state.scenes:
        char_ids = characters_in_scene(scene)
        breakdown = classify_scene_shots(scene, char_ids, client)
        location = locations_by_id[scene.location_id]
        all_shots.extend(build_shots_for_scene(scene, char_ids, breakdown, location, output_dir, base_dir))

    scene_state = scene_state.model_copy(update={"shots": all_shots})

    (output_dir / "scene_state.json").write_text(
        json.dumps(scene_state.model_dump(), indent=2), encoding="utf-8"
    )
    (output_dir / "shot_list.md").write_text(render_shot_list_md(scene_state), encoding="utf-8")
    return scene_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a shot list + camera framing from a scene_state.json.")
    parser.add_argument("--input", required=True, help="Path to an input scene_state.json")
    parser.add_argument("--output-dir", default="outputs", help="Directory to write outputs into")
    parser.add_argument("--model", default=None, help="Ollama model name (overrides OLLAMA_MODEL env var)")
    parser.add_argument(
        "--base-dir",
        default=None,
        help="Directory that asset paths embedded in --input (e.g. environment.preview_path) are "
        "relative to -- normally the producing stage's own root folder. Defaults to --input's directory.",
    )
    args = parser.parse_args()

    client = OllamaClient(model=args.model)
    base_dir = Path(args.base_dir) if args.base_dir else None
    try:
        run(Path(args.input), Path(args.output_dir), client=client, base_dir=base_dir)
    except (DesignError, OllamaError) as exc:
        print(f"Shot list generation failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote {args.output_dir}/scene_state.json, {args.output_dir}/shot_list.md, and {args.output_dir}/shots/")


if __name__ == "__main__":
    main()
