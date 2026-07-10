"""CLI: scene_state.json -> per-shot clips -> concatenated final_cut.mp4.

    python src/build_final_cut.py --input <path> --output-dir outputs
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ffmpeg_utils import CANVAS_SIZE, FPS, FfmpegError, build_shot_clip, concat_clips
from schema import AudioCue, FinalCut, SceneState, Shot


def audio_cues_for_shot(shot: Shot, all_cues: list[AudioCue]) -> list[AudioCue]:
    return [cue for cue in all_cues if cue.shot_id == shot.id]


def render_editing_md(scene_state: SceneState) -> str:
    lines = [f"# Editing — {scene_state.project.title}", ""]
    for scene in scene_state.scenes:
        lines.append(f"## Scene: {scene.id}")
        scene_shots = [s for s in scene_state.shots if s.scene_id == scene.id]
        for shot in sorted(scene_shots, key=lambda s: s.order):
            lines.append(f"- **{shot.id}**: [{shot.crop_path}]({shot.crop_path})")
        lines.append("")
    if scene_state.final_cut:
        lines.append(f"## Final cut: [{scene_state.final_cut.video_path}]({scene_state.final_cut.video_path})")
        lines.append(f"Duration: {scene_state.final_cut.duration_seconds:.1f}s, {scene_state.final_cut.fps}fps")
    return "\n".join(lines)


def resolve_shot_asset_paths(shot: Shot, assets_dir: Path) -> Shot:
    """lip_sync.gif_path is relative to the producing stage's root (Stage 07
    here) -- see the "Path convention" note in shared/scene_state_schema/
    README.md. Resolve it against assets_dir before ffmpeg touches it."""
    if not shot.lip_sync:
        return shot
    resolved = shot.lip_sync.model_copy(update={"gif_path": str((assets_dir / shot.lip_sync.gif_path).resolve())})
    return shot.model_copy(update={"lip_sync": resolved})


def resolve_cue_asset_path(cue: AudioCue, assets_dir: Path) -> AudioCue:
    return cue.model_copy(update={"audio_path": str((assets_dir / cue.audio_path).resolve())})


def run(input_path: Path, output_dir: Path, assets_dir: Path | None = None) -> SceneState:
    scene_state = SceneState.model_validate(json.loads(input_path.read_text(encoding="utf-8")))
    assets_dir = assets_dir or input_path.resolve().parent.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    clip_paths: list[str] = []
    total_duration = 0.0

    for scene in scene_state.scenes:
        scene_shots = sorted(
            (s for s in scene_state.shots if s.scene_id == scene.id), key=lambda s: s.order
        )
        for shot in scene_shots:
            shot_dir = output_dir / "shots" / shot.id
            clip_path = shot_dir / "clip.mp4"
            tmp_dir = shot_dir / "tmp"
            cues = [resolve_cue_asset_path(c, assets_dir) for c in audio_cues_for_shot(shot, scene_state.audio)]
            resolved_shot = resolve_shot_asset_paths(shot, assets_dir)
            duration = build_shot_clip(resolved_shot, cues, str(clip_path), tmp_dir)
            clip_paths.append(str(clip_path.as_posix()))
            total_duration += duration

    final_cut_path = output_dir / "final_cut.mp4"
    concat_clips(clip_paths, str(final_cut_path), output_dir / "tmp")

    final_cut = FinalCut(
        video_path=str(final_cut_path.as_posix()),
        duration_seconds=total_duration,
        fps=FPS,
        canvas_size=CANVAS_SIZE,
    )
    scene_state = scene_state.model_copy(update={"final_cut": final_cut})

    (output_dir / "scene_state.json").write_text(
        json.dumps(scene_state.model_dump(), indent=2), encoding="utf-8"
    )
    (output_dir / "editing.md").write_text(render_editing_md(scene_state), encoding="utf-8")
    return scene_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble the final cut from a scene_state.json.")
    parser.add_argument("--input", required=True, help="Path to an input scene_state.json")
    parser.add_argument("--output-dir", default="outputs", help="Directory to write outputs into")
    parser.add_argument(
        "--assets-dir",
        default=None,
        help="Stage 07 root (for lip_sync.gif_path / audio_path). Defaults to --input's grandparent "
        "directory, which is correct here since --input IS Stage 07's own output file.",
    )
    args = parser.parse_args()

    assets_dir = Path(args.assets_dir) if args.assets_dir else None
    try:
        run(Path(args.input), Path(args.output_dir), assets_dir)
    except FfmpegError as exc:
        print(f"Editing failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote {args.output_dir}/scene_state.json, {args.output_dir}/editing.md, and {args.output_dir}/final_cut.mp4")


if __name__ == "__main__":
    main()
