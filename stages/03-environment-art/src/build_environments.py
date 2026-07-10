"""CLI: scene_state.json -> per-location multiplane depth layers + updated scene_state.json.

    python src/build_environments.py --input <path> --output-dir outputs
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from layer_drawing import (
    compose_layers,
    draw_bunting,
    draw_fence_silhouette,
    draw_ground_plane,
    draw_hill_silhouette,
    draw_rooftop_row,
    draw_scrap_piles,
    draw_sky_gradient,
)
from ollama_client import OllamaClient, OllamaError
from prompts import PALETTES, SYSTEM_PROMPT, build_user_prompt
from schema import EnvironmentLayer, Location, LocationEnvironment, SceneState

MAX_ATTEMPTS = 3
VALID_ARCHETYPES = {"village", "junkyard"}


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


def parse_classification(raw_text: str) -> tuple[str, bool, dict]:
    json_text = extract_json(raw_text)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise DesignError(f"Model output was not valid JSON: {exc}") from exc

    archetype = data.get("archetype")
    is_festive = data.get("is_festive")
    palette_key = data.get("palette_key")

    if archetype not in VALID_ARCHETYPES:
        raise DesignError(f"Unknown archetype {archetype!r}, expected one of {VALID_ARCHETYPES}")
    if not isinstance(is_festive, bool):
        raise DesignError(f"is_festive must be true/false, got {is_festive!r}")
    if palette_key not in PALETTES:
        raise DesignError(f"Unknown palette_key {palette_key!r}, expected one of {list(PALETTES)}")

    return archetype, is_festive, PALETTES[palette_key]


def classify_location(location: Location, client: OllamaClient, max_attempts: int = MAX_ATTEMPTS) -> tuple[str, bool, dict]:
    last_error: Exception | None = None
    user_prompt = build_user_prompt(location.name, location.description)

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

    raise DesignError(f"Failed to classify {location.name!r} after {max_attempts} attempts: {last_error}")


def build_location_environment(
    location: Location, archetype: str, is_festive: bool, palette: dict, output_dir: Path
) -> LocationEnvironment:
    env_dir = output_dir / "environments" / location.id
    env_dir.mkdir(parents=True, exist_ok=True)

    sky = draw_sky_gradient(palette["sky_top"], palette["sky_horizon"])
    ground = draw_ground_plane(palette["ground"])

    if archetype == "village":
        far = draw_hill_silhouette(palette["ground"])
        mid = draw_rooftop_row(palette["accent"])
    else:  # junkyard
        far = draw_fence_silhouette(palette["accent"])
        mid = draw_scrap_piles(palette["accent"])

    if is_festive:
        bunting = draw_bunting(palette["accent"])
        mid.paste(bunting, (0, 0), bunting)

    layer_images = {"sky": sky, "far": far, "mid": mid, "ground": ground}
    depths = {"sky": 0.0, "far": 0.2, "mid": 0.5, "ground": 1.0}

    layers = []
    for name, image in layer_images.items():
        path = env_dir / f"{name}.png"
        image.save(path)
        layers.append(EnvironmentLayer(name=name, depth=depths[name], path=str(path.as_posix())))

    preview = compose_layers([layer_images["sky"], layer_images["far"], layer_images["mid"], layer_images["ground"]])
    preview_path = env_dir / "preview.png"
    preview.save(preview_path)

    layers_json_path = env_dir / "layers.json"
    layers_json_path.write_text(
        json.dumps([layer.model_dump() for layer in layers], indent=2), encoding="utf-8"
    )

    return LocationEnvironment(
        archetype=archetype,
        is_festive=is_festive,
        palette=palette,
        layers=layers,
        preview_path=str(preview_path.as_posix()),
    )


def render_environment_design_md(scene_state: SceneState) -> str:
    lines = [f"# Environment Design — {scene_state.project.title}", ""]
    for loc in scene_state.locations:
        lines.append(f"## {loc.name} (`{loc.id}`)")
        lines.append(f"{loc.description}")
        if loc.environment:
            lines.append(f"- Archetype: **{loc.environment.archetype}**")
            lines.append(f"- Festive: **{loc.environment.is_festive}**")
            lines.append(f"- Palette: `{loc.environment.palette}`")
            lines.append(f"- Preview: [{loc.environment.preview_path}]({loc.environment.preview_path})")
        lines.append("")
    return "\n".join(lines)


def run(input_path: Path, output_dir: Path, client: OllamaClient | None = None) -> SceneState:
    client = client or OllamaClient()
    scene_state = SceneState.model_validate(json.loads(input_path.read_text(encoding="utf-8")))

    output_dir.mkdir(parents=True, exist_ok=True)

    updated_locations = []
    for location in scene_state.locations:
        archetype, is_festive, palette = classify_location(location, client)
        environment = build_location_environment(location, archetype, is_festive, palette, output_dir)
        updated_locations.append(location.model_copy(update={"environment": environment}))

    scene_state = scene_state.model_copy(update={"locations": updated_locations})

    (output_dir / "scene_state.json").write_text(
        json.dumps(scene_state.model_dump(), indent=2), encoding="utf-8"
    )
    (output_dir / "environment_design.md").write_text(
        render_environment_design_md(scene_state), encoding="utf-8"
    )
    return scene_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Build multiplane environments from a scene_state.json.")
    parser.add_argument("--input", required=True, help="Path to an input scene_state.json")
    parser.add_argument("--output-dir", default="outputs", help="Directory to write outputs into")
    parser.add_argument("--model", default=None, help="Ollama model name (overrides OLLAMA_MODEL env var)")
    args = parser.parse_args()

    client = OllamaClient(model=args.model)
    try:
        run(Path(args.input), Path(args.output_dir), client=client)
    except (DesignError, OllamaError) as exc:
        print(f"Environment design failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote {args.output_dir}/scene_state.json, {args.output_dir}/environment_design.md, and {args.output_dir}/environments/")


if __name__ == "__main__":
    main()
