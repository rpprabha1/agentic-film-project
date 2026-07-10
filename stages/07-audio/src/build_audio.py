"""CLI: scene_state.json -> character voices, dialogue WAVs, per-shot
lip-sync overlay + SFX -> updated scene_state.json.

    python src/build_audio.py --input <path> --output-dir outputs
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from lipsync import (
    canvas_to_crop_position,
    compute_mouth_canvas_position,
    draw_mouth_overlay,
    extract_amplitude_envelope,
    load_rig_metadata,
)
from camera import characters_in_scene, placeholder_mark
from ollama_client import OllamaClient, OllamaError
from PIL import Image
from prompts import SYSTEM_PROMPT, build_user_prompt
from schema import AudioCue, Character, CharacterVoice, DialogueLine, Scene, SceneState, Shot, ShotLipSync
from sfx import synthesize_whoosh
from tts import pitch_shift_up, synthesize

MAX_ATTEMPTS = 5
BIRD_PITCH_FACTOR = 1.3
VALID_VOICE_IDS = {"david", "zira"}
VALID_RATES = {"slow", "normal", "fast"}
NUM_FRAMES = 8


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


def parse_voice_choice(raw_text: str) -> tuple[str, str]:
    json_text = extract_json(raw_text)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise DesignError(f"Model output was not valid JSON: {exc}") from exc

    voice_id = data.get("voice_id")
    rate = data.get("rate")
    if voice_id not in VALID_VOICE_IDS:
        raise DesignError(f"Unknown voice_id {voice_id!r}, expected one of {VALID_VOICE_IDS}")
    if rate not in VALID_RATES:
        raise DesignError(f"Unknown rate {rate!r}, expected one of {VALID_RATES}")
    return voice_id, rate


def classify_character_voice(character: Character, client: OllamaClient, max_attempts: int = MAX_ATTEMPTS) -> tuple[str, str]:
    user_prompt = build_user_prompt(character.name, character.description)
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
            return parse_voice_choice(raw)
        except (DesignError, OllamaError) as exc:
            last_error = exc

    raise DesignError(f"Failed to classify voice for {character.name!r} after {max_attempts} attempts: {last_error}")


def synthesize_scene_dialogue(
    scene: Scene, characters_by_id: dict[str, Character], output_dir: Path
) -> dict[int, AudioCue]:
    cues_by_beat: dict[int, AudioCue] = {}
    scene_dir = output_dir / "dialogue" / scene.id
    scene_dir.mkdir(parents=True, exist_ok=True)

    for i, beat in enumerate(scene.beats):
        if not isinstance(beat, DialogueLine):
            continue
        character = characters_by_id[beat.character_id]
        if not character.voice:
            raise DesignError(f"Character {character.id!r} has no voice (voice classification must run first)")

        audio_path = scene_dir / f"beat_{i}_{character.id}.wav"
        duration = synthesize(beat.line, character.voice.voice_id, character.voice.rate, str(audio_path))

        if character.rig and character.rig.archetype == "bird":
            duration = pitch_shift_up(str(audio_path), str(audio_path), factor=BIRD_PITCH_FACTOR)

        cues_by_beat[i] = AudioCue(
            id=f"{scene.id}_beat{i}_dialogue",
            type="dialogue",
            scene_id=scene.id,
            shot_id=None,
            beat_index=i,
            character_id=character.id,
            audio_path=str(audio_path.as_posix()),
            duration_seconds=duration,
        )
    return cues_by_beat


def build_shot_lip_sync_and_sfx(
    shot: Shot,
    scene: Scene,
    dialogue_cues_by_beat: dict[int, AudioCue],
    characters_by_id: dict[str, Character],
    character_assets_dir: Path,
    lighting_assets_dir: Path,
    output_dir: Path,
) -> tuple[ShotLipSync, list[AudioCue]]:
    if not shot.lighting:
        raise DesignError(f"Shot {shot.id!r} has no lighting (Stage 06 must run first)")

    shot_dir = output_dir / "shots" / shot.id / "audio"
    shot_dir.mkdir(parents=True, exist_ok=True)

    covered_cues = [
        dialogue_cues_by_beat[i] for i in range(shot.beat_start, shot.beat_end + 1) if i in dialogue_cues_by_beat
    ]

    mouth_crop_position = None
    envelope = None
    if covered_cues:
        cue = covered_cues[0]  # v1: at most one speaker's mouth animated per shot
        speaker = characters_by_id[cue.character_id]
        if speaker.rig and speaker.rig.archetype == "humanoid":
            char_ids = characters_in_scene(scene)
            mark = placeholder_mark(char_ids.index(speaker.id), len(char_ids))
            parts = load_rig_metadata(
                str(character_assets_dir / speaker.rig.skeleton_path),
                str(character_assets_dir / speaker.rig.texture_json_path),
            )
            canvas_pos = compute_mouth_canvas_position(parts, mark)
            mouth_crop_position = canvas_to_crop_position(canvas_pos, shot.camera_rect)
            envelope = extract_amplitude_envelope(cue.audio_path, num_samples=NUM_FRAMES)

    frame_paths = []
    frames = []
    for i, source_frame_path in enumerate(shot.lighting.frame_paths):
        frame = Image.open(lighting_assets_dir / source_frame_path)
        if mouth_crop_position is not None:
            frame = draw_mouth_overlay(frame, mouth_crop_position, envelope[i])
        frame_path = shot_dir / f"frame_{i}.png"
        frame.convert("RGB").save(frame_path)
        frame_paths.append(str(frame_path.as_posix()))
        frames.append(frame.convert("RGB"))

    gif_path = shot_dir / "audio.gif"
    frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=120, loop=0)

    sfx_cues: list[AudioCue] = []
    if shot.performance and any(c.animation == "flap_wings" for c in shot.performance.characters):
        whoosh_path = shot_dir / "sfx_whoosh.wav"
        duration = synthesize_whoosh(str(whoosh_path))
        sfx_cues.append(
            AudioCue(
                id=f"{shot.id}_sfx_whoosh",
                type="sfx",
                scene_id=scene.id,
                shot_id=shot.id,
                name="whoosh",
                audio_path=str(whoosh_path.as_posix()),
                duration_seconds=duration,
            )
        )

    return ShotLipSync(frame_paths=frame_paths, gif_path=str(gif_path.as_posix())), sfx_cues


def render_audio_md(scene_state: SceneState) -> str:
    lines = [f"# Audio — {scene_state.project.title}", "", "## Character voices"]
    for character in scene_state.characters:
        if character.voice:
            lines.append(f"- {character.name}: **{character.voice.voice_id}** ({character.voice.rate})")
    lines.append("")

    for scene in scene_state.scenes:
        lines.append(f"## Scene: {scene.id}")
        dialogue_cues = [c for c in scene_state.audio if c.type == "dialogue" and c.scene_id == scene.id]
        for cue in sorted(dialogue_cues, key=lambda c: c.beat_index):
            lines.append(f"- beat {cue.beat_index} ({cue.character_id}): [{cue.audio_path}]({cue.audio_path})")
        scene_shots = [s for s in scene_state.shots if s.scene_id == scene.id]
        for shot in sorted(scene_shots, key=lambda s: s.order):
            if shot.lip_sync:
                lines.append(f"- **{shot.id}**: [{shot.lip_sync.gif_path}]({shot.lip_sync.gif_path})")
        sfx_cues = [c for c in scene_state.audio if c.type == "sfx" and c.scene_id == scene.id]
        for cue in sfx_cues:
            lines.append(f"- SFX ({cue.name}, {cue.shot_id}): [{cue.audio_path}]({cue.audio_path})")
        lines.append("")
    return "\n".join(lines)


def run(
    input_path: Path,
    output_dir: Path,
    character_assets_dir: Path,
    lighting_assets_dir: Path,
    client: OllamaClient | None = None,
) -> SceneState:
    client = client or OllamaClient()
    scene_state = SceneState.model_validate(json.loads(input_path.read_text(encoding="utf-8")))
    output_dir.mkdir(parents=True, exist_ok=True)

    updated_characters = []
    for character in scene_state.characters:
        voice_id, rate = classify_character_voice(character, client)
        updated_characters.append(character.model_copy(update={"voice": CharacterVoice(voice_id=voice_id, rate=rate)}))
    scene_state = scene_state.model_copy(update={"characters": updated_characters})
    characters_by_id = {c.id: c for c in scene_state.characters}

    all_cues: list[AudioCue] = []
    updated_shots: list[Shot] = []

    for scene in scene_state.scenes:
        dialogue_cues_by_beat = synthesize_scene_dialogue(scene, characters_by_id, output_dir)

        scene_shots = [s for s in scene_state.shots if s.scene_id == scene.id]
        for shot in scene_shots:
            lip_sync, sfx_cues = build_shot_lip_sync_and_sfx(
                shot, scene, dialogue_cues_by_beat, characters_by_id, character_assets_dir, lighting_assets_dir, output_dir
            )
            for i in range(shot.beat_start, shot.beat_end + 1):
                if i in dialogue_cues_by_beat:
                    dialogue_cues_by_beat[i] = dialogue_cues_by_beat[i].model_copy(update={"shot_id": shot.id})
            all_cues.extend(sfx_cues)
            updated_shots.append(shot.model_copy(update={"lip_sync": lip_sync}))

        all_cues.extend(dialogue_cues_by_beat.values())

    scene_state = scene_state.model_copy(update={"shots": updated_shots, "audio": all_cues})

    (output_dir / "scene_state.json").write_text(
        json.dumps(scene_state.model_dump(), indent=2), encoding="utf-8"
    )
    (output_dir / "audio.md").write_text(render_audio_md(scene_state), encoding="utf-8")
    return scene_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate voice/lip-sync/SFX audio from a scene_state.json.")
    parser.add_argument("--input", required=True, help="Path to an input scene_state.json")
    parser.add_argument("--output-dir", default="outputs", help="Directory to write outputs into")
    parser.add_argument("--character-assets-dir", required=True, help="Stage 02 root (for character.rig.* paths)")
    parser.add_argument(
        "--lighting-assets-dir",
        default=None,
        help="Stage 06 root (for shot.lighting.frame_paths). Defaults to --input's grandparent directory "
        "(correct here since --input IS Stage 06's own output file).",
    )
    parser.add_argument("--model", default=None, help="Ollama model name (overrides OLLAMA_MODEL env var)")
    args = parser.parse_args()

    input_path = Path(args.input)
    lighting_assets_dir = Path(args.lighting_assets_dir) if args.lighting_assets_dir else input_path.resolve().parent.parent

    client = OllamaClient(model=args.model)
    try:
        run(input_path, Path(args.output_dir), Path(args.character_assets_dir), lighting_assets_dir, client=client)
    except (DesignError, OllamaError) as exc:
        print(f"Audio generation failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote {args.output_dir}/scene_state.json, {args.output_dir}/audio.md, {args.output_dir}/dialogue/, and {args.output_dir}/shots/")


if __name__ == "__main__":
    main()
