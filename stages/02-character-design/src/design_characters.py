"""CLI: scene_state.json -> per-character tinted rig + updated scene_state.json.

    python src/design_characters.py --input <path> --output-dir outputs
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from ollama_client import OllamaClient, OllamaError
from prompts import PALETTE, SYSTEM_PROMPT, build_user_prompt
from rig_utils import tint_image
from schema import Character, CharacterRig, SceneState

MAX_ATTEMPTS = 3
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "assets" / "rig_templates"
SPINE_TEMPLATE_DIR = TEMPLATES_DIR / "humanoid_spine"
VALID_ARCHETYPES = {"bird", "humanoid"}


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


def parse_classification(raw_text: str) -> tuple[str, str]:
    json_text = extract_json(raw_text)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise DesignError(f"Model output was not valid JSON: {exc}") from exc

    archetype = data.get("archetype")
    palette_key = data.get("palette_key")

    if archetype not in VALID_ARCHETYPES:
        raise DesignError(f"Unknown archetype {archetype!r}, expected one of {VALID_ARCHETYPES}")
    if palette_key not in PALETTE:
        raise DesignError(f"Unknown palette_key {palette_key!r}, expected one of {list(PALETTE)}")

    return archetype, PALETTE[palette_key]


def classify_character(character: Character, client: OllamaClient, max_attempts: int = MAX_ATTEMPTS) -> tuple[str, str]:
    last_error: Exception | None = None
    user_prompt = build_user_prompt(character.name, character.description)

    for _attempt in range(1, max_attempts + 1):
        prompt = user_prompt
        if last_error is not None:
            prompt += (
                f"\n\nYour previous attempt failed with this error, fix it and "
                f"return ONLY corrected JSON: {last_error}"
            )
        try:
            raw = client.generate(prompt, system=SYSTEM_PROMPT)
            return parse_classification(raw)
        except (DesignError, OllamaError) as exc:
            last_error = exc

    raise DesignError(f"Failed to classify {character.name!r} after {max_attempts} attempts: {last_error}")


def build_character_rig(character: Character, archetype: str, hex_color: str, output_dir: Path) -> CharacterRig:
    template_dir = TEMPLATES_DIR / archetype
    rig_dir = output_dir / "rigs" / character.id
    rig_dir.mkdir(parents=True, exist_ok=True)

    from PIL import Image

    manifest_path = template_dir / "manifest.json"
    if manifest_path.exists():
        # Pre-rendered frame-sequence rig (e.g. Dark Assassin) -- no
        # skeleton/atlas, just N whole-character frame images per animation
        # to tint.
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        frame_sets: dict[str, list[str]] = {}
        for animation, rel_paths in manifest["animations"].items():
            out_dir = rig_dir / animation
            out_dir.mkdir(parents=True, exist_ok=True)
            frame_paths = []
            for i, rel_path in enumerate(rel_paths):
                frame = Image.open(template_dir / rel_path)
                out_path = out_dir / f"frame_{i}.png"
                tint_image(frame, hex_color).save(out_path)
                frame_paths.append(str(out_path.as_posix()))
            frame_sets[animation] = frame_paths

        preview = Image.open(template_dir / "preview.png")
        tint_image(preview, hex_color).save(rig_dir / "preview.png")

        spine_fields = {}
        if SPINE_TEMPLATE_DIR.exists():
            # Live bone-posed Spine rig (see Stage 05's spine_rig.py) --
            # skeleton.json/atlas.txt are pure data, copied verbatim; only
            # the atlas texture image needs per-character tinting.
            shutil.copy(SPINE_TEMPLATE_DIR / "skeleton.json", rig_dir / "spine_skeleton.json")
            shutil.copy(SPINE_TEMPLATE_DIR / "atlas.txt", rig_dir / "spine_atlas.txt")
            spine_texture = Image.open(SPINE_TEMPLATE_DIR / "texture.png")
            tint_image(spine_texture, hex_color).save(rig_dir / "spine_texture.png")
            spine_fields = {
                "spine_skeleton_path": str((rig_dir / "spine_skeleton.json").as_posix()),
                "spine_atlas_path": str((rig_dir / "spine_atlas.txt").as_posix()),
                "spine_texture_path": str((rig_dir / "spine_texture.png").as_posix()),
            }

        return CharacterRig(
            archetype=archetype,
            palette=hex_color,
            preview_path=str((rig_dir / "preview.png").as_posix()),
            frame_sets=frame_sets,
            **spine_fields,
        )

    shutil.copy(template_dir / "skeleton.json", rig_dir / "skeleton.json")
    shutil.copy(template_dir / "texture.json", rig_dir / "texture.json")

    texture = Image.open(template_dir / "texture.png")
    tint_image(texture, hex_color).save(rig_dir / "texture.png")

    preview = Image.open(template_dir / "preview.png")
    tint_image(preview, hex_color).save(rig_dir / "preview.png")

    return CharacterRig(
        archetype=archetype,
        palette=hex_color,
        skeleton_path=str((rig_dir / "skeleton.json").as_posix()),
        texture_json_path=str((rig_dir / "texture.json").as_posix()),
        texture_png_path=str((rig_dir / "texture.png").as_posix()),
        preview_path=str((rig_dir / "preview.png").as_posix()),
    )


def render_character_design_md(scene_state: SceneState) -> str:
    lines = [f"# Character Design — {scene_state.project.title}", ""]
    for char in scene_state.characters:
        lines.append(f"## {char.name} (`{char.id}`)")
        lines.append(f"{char.description}")
        if char.rig:
            lines.append(f"- Archetype: **{char.rig.archetype}**")
            lines.append(f"- Palette: `{char.rig.palette}`")
            lines.append(f"- Preview: [{char.rig.preview_path}]({char.rig.preview_path})")
        lines.append("")
    return "\n".join(lines)


def run(input_path: Path, output_dir: Path, client: OllamaClient | None = None) -> SceneState:
    client = client or OllamaClient()
    scene_state = SceneState.model_validate(json.loads(input_path.read_text(encoding="utf-8")))

    output_dir.mkdir(parents=True, exist_ok=True)

    updated_characters = []
    for character in scene_state.characters:
        archetype, hex_color = classify_character(character, client)
        rig = build_character_rig(character, archetype, hex_color, output_dir)
        updated_characters.append(character.model_copy(update={"rig": rig}))

    scene_state = scene_state.model_copy(update={"characters": updated_characters})

    (output_dir / "scene_state.json").write_text(
        json.dumps(scene_state.model_dump(), indent=2), encoding="utf-8"
    )
    (output_dir / "character_design.md").write_text(render_character_design_md(scene_state), encoding="utf-8")
    return scene_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Design rigged characters from a scene_state.json.")
    parser.add_argument("--input", required=True, help="Path to an input scene_state.json")
    parser.add_argument("--output-dir", default="outputs", help="Directory to write outputs into")
    parser.add_argument("--model", default=None, help="Ollama model name (overrides OLLAMA_MODEL env var)")
    args = parser.parse_args()

    client = OllamaClient(model=args.model)
    try:
        run(Path(args.input), Path(args.output_dir), client=client)
    except (DesignError, OllamaError) as exc:
        print(f"Character design failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote {args.output_dir}/scene_state.json, {args.output_dir}/character_design.md, and {args.output_dir}/rigs/")


if __name__ == "__main__":
    main()
