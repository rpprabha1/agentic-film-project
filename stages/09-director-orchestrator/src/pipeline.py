"""Stage definitions and CLI-arg wiring for Stages 01-08.

Encodes, in one place, exactly the commands a human would otherwise type
by hand to run the pipeline end to end -- including each stage's
asset-base-dir flags (see the repeated "Path convention" notes in
ARCHITECTURE.md/shared/scene_state_schema/README.md). This does not
change how any stage works; it just centralizes the wiring.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
STAGES_DIR = REPO_ROOT / "stages"


@dataclass(frozen=True)
class StageDef:
    number: int
    dir_name: str
    script: str

    @property
    def stage_dir(self) -> Path:
        return STAGES_DIR / self.dir_name

    @property
    def venv_python(self) -> Path:
        return self.stage_dir / ".venv" / "Scripts" / "python.exe"

    @property
    def script_path(self) -> Path:
        return self.stage_dir / "src" / self.script

    @property
    def output_scene_state(self) -> Path:
        return self.stage_dir / "outputs" / "scene_state.json"


STAGE_DEFS: dict[int, StageDef] = {
    1: StageDef(1, "01-script-story", "generate_story.py"),
    2: StageDef(2, "02-character-design", "design_characters.py"),
    3: StageDef(3, "03-environment-art", "build_environments.py"),
    4: StageDef(4, "04-cinematography", "build_shot_list.py"),
    5: StageDef(5, "05-animation-performance", "build_performance.py"),
    6: StageDef(6, "06-lighting", "build_lighting.py"),
    7: StageDef(7, "07-audio", "build_audio.py"),
    8: StageDef(8, "08-editing", "build_final_cut.py"),
}

FIRST_STAGE = min(STAGE_DEFS)
LAST_STAGE = max(STAGE_DEFS)


def build_args(stage_number: int, logline: str | None = None) -> list[str]:
    """CLI args (excluding the script path itself) for a given stage."""
    if stage_number not in STAGE_DEFS:
        raise ValueError(f"Unknown stage number {stage_number}")
    stage = STAGE_DEFS[stage_number]
    output_dir = str(stage.stage_dir / "outputs")

    if stage_number == 1:
        if not logline:
            raise ValueError("Stage 1 requires a logline")
        return ["--logline", logline, "--output-dir", output_dir]

    input_path = str(STAGE_DEFS[stage_number - 1].output_scene_state)

    if stage_number in (2, 3, 6, 8):
        # These stages' own asset-base-dir defaults already resolve
        # correctly when run in this exact sequence (their --input is
        # always the immediately preceding stage's own output).
        return ["--input", input_path, "--output-dir", output_dir]

    if stage_number == 4:
        return ["--input", input_path, "--base-dir", str(STAGE_DEFS[3].stage_dir), "--output-dir", output_dir]

    if stage_number == 5:
        return [
            "--input", input_path,
            "--character-assets-dir", str(STAGE_DEFS[2].stage_dir),
            "--environment-assets-dir", str(STAGE_DEFS[3].stage_dir),
            "--output-dir", output_dir,
        ]

    if stage_number == 7:
        return [
            "--input", input_path,
            "--character-assets-dir", str(STAGE_DEFS[2].stage_dir),
            "--output-dir", output_dir,
        ]

    raise ValueError(f"Unknown stage number {stage_number}")
