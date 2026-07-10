"""CLI: idea (a logline) -> structured scene outline + dialogue -> outputs/.

    python src/generate_story.py --logline "..." --output-dir outputs
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from pydantic import ValidationError

from ollama_client import OllamaClient, OllamaError
from prompts import SYSTEM_PROMPT, build_user_prompt
from schema import ActionBeat, DialogueLine, SceneState

MAX_ATTEMPTS = 3


class GenerationError(RuntimeError):
    pass


def extract_json(text: str) -> str:
    """Pull a JSON object out of LLM output that may include stray prose or fences."""
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fenced:
        return fenced.group(1)

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise GenerationError(f"No JSON object found in model output: {text!r}")
    return text[start : end + 1]


def parse_scene_state(raw_text: str) -> SceneState:
    json_text = extract_json(raw_text)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise GenerationError(f"Model output was not valid JSON: {exc}") from exc

    try:
        return SceneState.model_validate(data)
    except ValidationError as exc:
        raise GenerationError(f"Model output did not match schema: {exc}") from exc


def generate_scene_state(premise: str, client: OllamaClient, max_attempts: int = MAX_ATTEMPTS) -> SceneState:
    last_error: Exception | None = None
    user_prompt = build_user_prompt(premise)

    for attempt in range(1, max_attempts + 1):
        prompt = user_prompt
        if last_error is not None:
            prompt += (
                f"\n\nYour previous attempt failed with this error, fix it and "
                f"return ONLY corrected JSON: {last_error}"
            )
        try:
            raw = client.generate(prompt, system=SYSTEM_PROMPT, format_json=False)
            return parse_scene_state(raw)
        except (GenerationError, OllamaError) as exc:
            last_error = exc

    raise GenerationError(f"Failed to generate a valid scene state after {max_attempts} attempts: {last_error}")


def render_script_md(scene_state: SceneState) -> str:
    lines = [f"# {scene_state.project.title}", "", f"*{scene_state.project.logline}*", ""]

    lines.append("## Characters")
    for char in scene_state.characters:
        lines.append(f"- **{char.name}** (`{char.id}`) — {char.description}")
    lines.append("")

    lines.append("## Locations")
    for loc in scene_state.locations:
        lines.append(f"- **{loc.name}** (`{loc.id}`) — {loc.description}")
    lines.append("")

    char_names = {c.id: c.name for c in scene_state.characters}
    loc_names = {l.id: l.name for l in scene_state.locations}

    for scene in scene_state.scenes:
        lines.append(f"## Scene: {scene.id} — {loc_names.get(scene.location_id, scene.location_id)}")
        lines.append(f"*{scene.summary}*")
        lines.append("")
        for beat in scene.beats:
            if isinstance(beat, DialogueLine):
                name = char_names.get(beat.character_id, beat.character_id)
                lines.append(f"**{name.upper()}:** {beat.line}")
            elif isinstance(beat, ActionBeat):
                lines.append(f"*({beat.description})*")
        lines.append("")

    return "\n".join(lines)


def run(premise: str, output_dir: Path, client: OllamaClient | None = None) -> SceneState:
    client = client or OllamaClient()
    scene_state = generate_scene_state(premise, client)

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "scene_state.json").write_text(
        json.dumps(scene_state.model_dump(), indent=2), encoding="utf-8"
    )
    (output_dir / "script.md").write_text(render_script_md(scene_state), encoding="utf-8")
    return scene_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a scene outline + dialogue from a logline.")
    parser.add_argument("--logline", required=True, help="The one-line story premise.")
    parser.add_argument("--output-dir", default="outputs", help="Directory to write scene_state.json and script.md")
    parser.add_argument("--model", default=None, help="Ollama model name (overrides OLLAMA_MODEL env var)")
    args = parser.parse_args()

    client = OllamaClient(model=args.model)
    try:
        run(args.logline, Path(args.output_dir), client=client)
    except (GenerationError, OllamaError) as exc:
        print(f"Generation failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote {args.output_dir}/scene_state.json and {args.output_dir}/script.md")


if __name__ == "__main__":
    main()
