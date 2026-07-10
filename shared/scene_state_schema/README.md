# Shared Scene State Schema

This is the shared data contract every stage reads from and/or writes to.
It exists specifically to prevent the coordination failures documented in
multi-agent-system research (agents losing track of character position,
props, continuity, etc. across stage boundaries).

Status: **v0.8.0 — amended by Stage 08** (adds top-level `final_cut`),
pending human approval of Stage 08's sample output (see
`stages/08-editing/STAGE.md`). Stage 09 (Director/Orchestrator) is the
last stage and coordinates the others rather than adding new scene-state
fields — this is likely the last schema-shape amendment.

Any change to this schema is a Rule 5 event — log it in `ARCHITECTURE.md`.
See `[2026-07-10] Scene-state schema finalized (v0.1.0)`,
`[2026-07-10] Rig art source: CC0 assets cut into parts, not DragonBones'
own demo assets` (introduces `rig`),
`[2026-07-10] Environment art: procedural Pillow-drawn layers, not a
licensed asset pack` (introduces `environment`),
`[2026-07-10] Stage 03/04 "staging" scope split + shot list schema
(v0.4.0)` (introduces `shots`, and the path convention below),
`[2026-07-10] Stage 05: rig posing/compositing approach + performance
schema (v0.5.0)` (introduces `performance`),
`[2026-07-10] Stage 06: lighting/color-grade presets + schema (v0.6.0)`
(introduces `lighting`),
`[2026-07-10] Stage 07: TTS engine, lip-sync scope, and audio schema
(v0.7.0)` (introduces `voice`, `audio`, `lip_sync`), and
`[2026-07-10] Stage 08: ffmpeg instead of Remotion, final_cut schema`
(introduces `final_cut`) for the decision records.

## Path convention

Any path embedded in this schema (e.g. `rig.texture_png_path`,
`environment.preview_path`, `shots[].preview_path`) is relative to the
**producing stage's own root folder** (`stages/NN-name/`), not to whatever
directory a later stage happens to run from. Every stage so far writes its
output to `<stage_root>/outputs/scene_state.json` and stores paths like
`outputs/...` relative to `<stage_root>/`. A consuming stage must resolve
embedded paths against the *producing* stage's root, not against its own
`--input` file's directory (those are usually different folders). See
Stage 04's `--base-dir` CLI option for how this is handled in practice.

**Growing pain, flagged in Stage 05's `ARCHITECTURE.md` entry**: Stage 05
already needs three separate base-dir concerns (Stage 02's root for `rig.*`,
Stage 03's root for `environment.*`, and Stage 04's root implicitly via
`--input`'s own directory). If a later stage needs a fourth, consider
normalizing embedded paths to absolute at the point a stage first reads
them, rather than adding yet another CLI flag.

## Ownership model (per Rule 2/3 in `CLAUDE.md`)

Per Rule 2, stages never import each other's code, so there is no single
"canonical" pydantic module — each stage keeps its **own typed copy** of
this contract (e.g. `stages/01-script-story/src/schema.py`,
`stages/02-character-design/src/schema.py`,
`stages/03-environment-art/src/schema.py`,
`stages/04-cinematography/src/schema.py`,
`stages/05-animation-performance/src/schema.py`,
`stages/06-lighting/src/schema.py`,
`stages/07-audio/src/schema.py`,
`stages/08-editing/src/schema.py`), extended with whatever fields that
stage itself introduces. **This README is the source of truth.** If a
stage's local copy ever diverges from what's documented here, the copy is
wrong and should be fixed to match this doc (not the other way around).

## v0.8.0 shape

```json
{
  "project": { "title": "string", "logline": "string" },
  "characters": [
    {
      "id": "string (snake_case, unique)",
      "name": "string",
      "description": "string",
      "rig": {
        "archetype": "\"bird\" | \"humanoid\"",
        "palette": "string (hex color, e.g. #4A90D9)",
        "skeleton_path": "string (path to a DragonBones-style skeleton.json)",
        "texture_json_path": "string (path to the texture atlas descriptor)",
        "texture_png_path": "string (path to the texture atlas image)",
        "preview_path": "string (path to a composed preview PNG for human review)"
      },
      "voice": {
        "voice_id": "\"david\" | \"zira\" (a Windows SAPI voice, see the Stage 07 ARCHITECTURE.md entry)",
        "rate": "\"slow\" | \"normal\" | \"fast\""
      }
    }
  ],
  "locations": [
    {
      "id": "string (snake_case, unique)",
      "name": "string",
      "description": "string",
      "environment": {
        "archetype": "\"village\" | \"junkyard\"",
        "is_festive": "boolean",
        "palette": "dict of hex colors, e.g. {sky_top, sky_horizon, ground, accent}",
        "layers": [
          { "name": "\"sky\" | \"far\" | \"mid\" | \"ground\"", "depth": "float 0.0-1.0", "path": "string" }
        ],
        "preview_path": "string (path to a composed preview PNG for human review)"
      }
    }
  ],
  "scenes": [
    {
      "id": "string (snake_case, unique)",
      "location_id": "string (must match a locations[].id)",
      "summary": "string",
      "beats": [
        { "type": "action", "description": "string" },
        { "type": "dialogue", "character_id": "string (must match a characters[].id)", "line": "string" }
      ]
    }
  ],
  "shots": [
    {
      "id": "string (unique, e.g. {scene_id}_shot{n})",
      "scene_id": "string (must match a scenes[].id)",
      "order": "int (sequence within the scene)",
      "shot_type": "\"wide\" | \"medium\" | \"close_up\"",
      "focus_character_id": "string or null (must match a characters[].id when set)",
      "beat_start": "int (index into scenes[].beats)",
      "beat_end": "int (index into scenes[].beats)",
      "duration_hint_seconds": "float",
      "camera_rect": { "x": "float", "y": "float", "width": "float", "height": "float" },
      "preview_path": "string (full background + red framing-rectangle overlay, for human review)",
      "crop_path": "string (the framed region cropped + scaled up -- 'what the camera sees')",
      "performance": {
        "characters": [
          { "character_id": "string (must match a characters[].id)", "animation": "\"idle\" | \"flap_wings\"" }
        ],
        "frame_paths": ["string (one per animation frame, cropped+scaled to this shot's framing)"],
        "gif_path": "string (looping animated GIF combining frame_paths, for one-glance human review)"
      },
      "lighting": {
        "preset": "\"bright_day\" | \"golden_hour\" | \"overcast\" | \"moody_dusk\"",
        "frame_paths": ["string (one per frame, color-graded from performance.frame_paths)"],
        "gif_path": "string (looping animated GIF combining frame_paths, for one-glance human review)"
      },
      "lip_sync": {
        "frame_paths": ["string (one per frame, lighting.frame_paths + a mouth-indicator overlay if applicable)"],
        "gif_path": "string (looping animated GIF combining frame_paths, for one-glance human review)"
      }
    }
  ],
  "audio": [
    {
      "id": "string (unique)",
      "type": "\"dialogue\" | \"sfx\"",
      "scene_id": "string (must match a scenes[].id)",
      "shot_id": "string or null (must match a shots[].id when set)",
      "beat_index": "int or null (dialogue only -- index into the scene's beats)",
      "character_id": "string or null (dialogue only -- must match a characters[].id)",
      "name": "string or null (sfx only -- e.g. \"whoosh\")",
      "audio_path": "string (path to a WAV file)",
      "duration_seconds": "float"
    }
  ],
  "final_cut": {
    "video_path": "string (path to the assembled final_cut.mp4)",
    "duration_seconds": "float",
    "fps": "int",
    "canvas_size": ["int", "int"]
  },
  "version": "0.8.0"
}
```

Stage 01 populates `project`, `characters` (without `rig`/`voice`),
`locations` (without `environment`), and `scenes`. Stage 02 populates each
character's `rig` field. Stage 03 populates each location's `environment`
field. Stage 04 populates the top-level `shots` list. Stage 05 populates
each shot's `performance` field. Stage 06 populates each shot's `lighting`
field. Stage 07 populates each character's `voice` field, each shot's
`lip_sync` field, and the top-level `audio` list. Stage 08 populates the
top-level `final_cut` field (`rig`/`environment`/`performance`/`lighting`/
`lip_sync`/`voice`/`final_cut` are all optional/nullable — absent until
their stage has run; `shots` and `audio` default to empty lists until
Stage 04/07 respectively have run).

Every `shots[]` entry must, in order, cover every beat index in its
scene's `beats` exactly once (no gaps, no overlaps) — `beat_start`/
`beat_end` are how a later stage (e.g. Editing) knows which shot covers
which line/action. `camera_rect` is expressed in the location's
environment canvas coordinate space (960x540, per Stage 03) and is
currently centered using a placeholder blocking scheme (characters evenly
spaced along the ground line), not real staging — see the Stage 03/04
scope-split `ARCHITECTURE.md` entry.

The `skeleton.json`/`texture.json` shape referenced by `rig` is a hand-built
minimal subset of the real DragonBones format (armature/bone/slot/skin,
`SubTexture` rects) — see the DragonBones-engine `ARCHITECTURE.md` entry.
Stage 05 now reads and poses these rigs directly in Python/Pillow (not a
real DragonBones runtime) — see its `ARCHITECTURE.md` entry for the posing
approach and its limitations (e.g. no true joint pivot for wing rotation).

The `environment.layers` list is ordered back-to-front (`sky` → `far` →
`mid` → `ground`); `depth` is a placeholder parallax-speed hint (0.0 =
farthest/slowest, 1.0 = nearest/fastest) for Stage 04 (Cinematography)'s
multiplane camera to use when it pans/zooms — not yet consumed by any
stage.
