"""CLI: scene_state.json -> per-shot animated performance previews + updated scene_state.json.

    python src/build_performance.py --input <path> \
        --character-assets-dir <stage02 root> --environment-assets-dir <stage03 root> \
        --output-dir outputs
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from functools import partial

from camera import characters_in_scene, placeholder_mark
from ollama_client import OllamaClient, OllamaError
from posing import NUM_FRAMES, compose_scene_frame, paste_character, paste_frame_character, scale_rig
from prompts import SYSTEM_PROMPT, build_user_prompt
from PIL import Image
from rig_loader import load_rig
from schema import Character, CharacterPerformance, Scene, SceneState, Shot, ShotPerformance
from spine_atlas import parse_atlas
from spine_rig import animation_duration, canvas_size_and_origin, evaluate_pose, load_skeleton, render_pose

MAX_ATTEMPTS = 5
VALID_ANIMATIONS = {
    "idle", "flap_wings", "walk", "run", "attack", "walk_attack", "run_attack",
    "jump", "jump_airborne", "jump_airborne_attack", "jump_land", "hurt", "die",
}
BIRD_ONLY_ANIMATIONS = {"flap_wings"}
# Our animation vocabulary vs. the Spine skeleton's own animation-clip names
# (all lowercase to match ours except this one, authored that way upstream).
SPINE_ANIMATION_NAMES = {"attack": "Attack"}
HUMANOID_ONLY_ANIMATIONS = VALID_ANIMATIONS - {"idle"} - BIRD_ONLY_ANIMATIONS
CROP_TARGET_WIDTH = 640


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


def parse_animation_choice(raw_text: str, archetype: str) -> str:
    json_text = extract_json(raw_text)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise DesignError(f"Model output was not valid JSON: {exc}") from exc

    animation = data.get("animation")
    if animation not in VALID_ANIMATIONS:
        raise DesignError(f"Unknown animation {animation!r}, expected one of {VALID_ANIMATIONS}")
    if animation in BIRD_ONLY_ANIMATIONS and archetype != "bird":
        raise DesignError(f"animation {animation!r} is only valid for archetype 'bird', got {archetype!r}")
    if animation in HUMANOID_ONLY_ANIMATIONS and archetype != "humanoid":
        raise DesignError(f"animation {animation!r} is only valid for archetype 'humanoid', got {archetype!r}")

    return animation


def classify_character_animation(
    character: Character, scene_summary: str, client: OllamaClient, max_attempts: int = MAX_ATTEMPTS
) -> str:
    archetype = character.rig.archetype
    user_prompt = build_user_prompt(character.name, character.description, archetype, scene_summary)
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
            return parse_animation_choice(raw, archetype)
        except (DesignError, OllamaError) as exc:
            last_error = exc

    raise DesignError(f"Failed to classify animation for {character.name!r} after {max_attempts} attempts: {last_error}")


def render_spine_frames(character: Character, animation: str, character_assets_dir: Path) -> list[Image.Image]:
    """Render `NUM_FRAMES` evenly-spaced poses across one loop of
    `animation`, live, from the character's actual Spine bone skeleton
    (see `spine_rig.py`) -- the humanoid archetype's primary rendering
    path (see the [2026-07-11] ARCHITECTURE.md entry on adopting this over
    the earlier baked `frame_sets` approach)."""
    rig = character.rig
    skeleton = load_skeleton(character_assets_dir / rig.spine_skeleton_path)
    regions = parse_atlas(character_assets_dir / rig.spine_atlas_path)
    texture = Image.open(character_assets_dir / rig.spine_texture_path)
    canvas_size, origin = canvas_size_and_origin(skeleton)

    spine_animation = SPINE_ANIMATION_NAMES.get(animation, animation)
    duration = animation_duration(skeleton, spine_animation)

    frames = []
    for i in range(NUM_FRAMES):
        t = duration * i / NUM_FRAMES if duration > 0 else 0.0
        worlds = evaluate_pose(skeleton, spine_animation, t)
        frames.append(render_pose(skeleton, worlds, regions, texture, canvas_size, origin))
    return frames


def render_scene_frames(
    scene: Scene,
    characters_by_id: dict[str, Character],
    background: Image.Image,
    client: OllamaClient,
    character_assets_dir: Path,
) -> tuple[list[Image.Image], list[CharacterPerformance]]:
    char_ids = characters_in_scene(scene)
    performances: list[CharacterPerformance] = []
    paste_fns = []

    for index, char_id in enumerate(char_ids):
        character = characters_by_id[char_id]
        if not character.rig:
            raise DesignError(f"Character {char_id!r} has no rig (Stage 02 must run first)")

        animation = classify_character_animation(character, scene.summary, client)
        performances.append(CharacterPerformance(character_id=char_id, animation=animation))
        mark = placeholder_mark(index, len(char_ids))

        if character.rig.spine_skeleton_path:
            # Live bone-posed Spine rig (see spine_rig.py) -- the
            # humanoid archetype's primary rendering path.
            frames_for_char = render_spine_frames(character, animation, character_assets_dir)
            paste_fns.append(partial(paste_frame_character, frames=frames_for_char, mark=mark))
        elif character.rig.frame_sets:
            # Pre-rendered frame-sequence rig (e.g. Dark Assassin) -- no
            # parts/bones, just whole-character images per frame, per
            # baked animation. Falls back to "idle" if the classified
            # animation has no baked frame set for this rig. Kept as a
            # fallback for rigs with no Spine skeleton reference.
            frame_set = character.rig.frame_sets.get(animation, character.rig.frame_sets["idle"])
            frames_for_char = [Image.open(character_assets_dir / p).convert("RGBA") for p in frame_set]
            paste_fns.append(partial(paste_frame_character, frames=frames_for_char, mark=mark))
        else:
            rig = load_rig(
                str(character_assets_dir / character.rig.skeleton_path),
                str(character_assets_dir / character.rig.texture_json_path),
                str(character_assets_dir / character.rig.texture_png_path),
            )
            scaled_rig = scale_rig(rig, target_height=130)
            paste_fns.append(partial(paste_character, rig=scaled_rig, mark=mark, animation=animation, num_frames=NUM_FRAMES))

    frames = [compose_scene_frame(background, paste_fns, i, NUM_FRAMES) for i in range(NUM_FRAMES)]
    return frames, performances


def build_shot_performance(shot: Shot, scene_frames: list[Image.Image], performances: list[CharacterPerformance], output_dir: Path) -> ShotPerformance:
    shot_dir = output_dir / "shots" / shot.id / "performance"
    shot_dir.mkdir(parents=True, exist_ok=True)

    rect = shot.camera_rect
    crop_box = (int(rect.x), int(rect.y), int(rect.x + rect.width), int(rect.y + rect.height))
    scale = CROP_TARGET_WIDTH / (crop_box[2] - crop_box[0])
    target_height = int((crop_box[3] - crop_box[1]) * scale)

    frame_paths = []
    cropped_frames = []
    for i, frame in enumerate(scene_frames):
        cropped = frame.crop(crop_box).resize((CROP_TARGET_WIDTH, target_height))
        frame_path = shot_dir / f"frame_{i}.png"
        cropped.save(frame_path)
        frame_paths.append(str(frame_path.as_posix()))
        cropped_frames.append(cropped.convert("RGB"))

    gif_path = shot_dir / "performance.gif"
    cropped_frames[0].save(
        gif_path, save_all=True, append_images=cropped_frames[1:], duration=120, loop=0
    )

    return ShotPerformance(characters=performances, frame_paths=frame_paths, gif_path=str(gif_path.as_posix()))


def render_performance_md(scene_state: SceneState) -> str:
    lines = [f"# Performance — {scene_state.project.title}", ""]
    for scene in scene_state.scenes:
        lines.append(f"## Scene: {scene.id}")
        scene_shots = [s for s in scene_state.shots if s.scene_id == scene.id]
        if scene_shots and scene_shots[0].performance:
            for perf_char in scene_shots[0].performance.characters:
                lines.append(f"- {perf_char.character_id}: **{perf_char.animation}**")
        lines.append("")
        for shot in sorted(scene_shots, key=lambda s: s.order):
            if shot.performance:
                lines.append(f"- **{shot.id}**: [{shot.performance.gif_path}]({shot.performance.gif_path})")
        lines.append("")
    return "\n".join(lines)


def run(
    input_path: Path,
    output_dir: Path,
    character_assets_dir: Path,
    environment_assets_dir: Path,
    client: OllamaClient | None = None,
) -> SceneState:
    client = client or OllamaClient()
    scene_state = SceneState.model_validate(json.loads(input_path.read_text(encoding="utf-8")))
    characters_by_id = {c.id: c for c in scene_state.characters}
    locations_by_id = {loc.id: loc for loc in scene_state.locations}

    output_dir.mkdir(parents=True, exist_ok=True)

    updated_shots: list[Shot] = []
    for scene in scene_state.scenes:
        location = locations_by_id[scene.location_id]
        if not location.environment:
            raise DesignError(f"Location {location.id!r} has no environment (Stage 03 must run first)")
        background = Image.open(environment_assets_dir / location.environment.preview_path).convert("RGBA")

        scene_frames, performances = render_scene_frames(scene, characters_by_id, background, client, character_assets_dir)

        scene_shots = [s for s in scene_state.shots if s.scene_id == scene.id]
        for shot in scene_shots:
            performance = build_shot_performance(shot, scene_frames, performances, output_dir)
            updated_shots.append(shot.model_copy(update={"performance": performance}))

    scene_state = scene_state.model_copy(update={"shots": updated_shots})

    (output_dir / "scene_state.json").write_text(
        json.dumps(scene_state.model_dump(), indent=2), encoding="utf-8"
    )
    (output_dir / "performance.md").write_text(render_performance_md(scene_state), encoding="utf-8")
    return scene_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Build animated performance previews from a scene_state.json.")
    parser.add_argument("--input", required=True, help="Path to an input scene_state.json")
    parser.add_argument("--output-dir", default="outputs", help="Directory to write outputs into")
    parser.add_argument("--character-assets-dir", required=True, help="Stage 02 root (for character.rig.* paths)")
    parser.add_argument("--environment-assets-dir", required=True, help="Stage 03 root (for location.environment.* paths)")
    parser.add_argument("--model", default=None, help="Ollama model name (overrides OLLAMA_MODEL env var)")
    args = parser.parse_args()

    client = OllamaClient(model=args.model)
    try:
        run(
            Path(args.input),
            Path(args.output_dir),
            Path(args.character_assets_dir),
            Path(args.environment_assets_dir),
            client=client,
        )
    except (DesignError, OllamaError) as exc:
        print(f"Performance generation failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote {args.output_dir}/scene_state.json, {args.output_dir}/performance.md, and {args.output_dir}/shots/")


if __name__ == "__main__":
    main()
