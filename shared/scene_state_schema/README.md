# Shared Scene State Schema

This is the shared data contract every stage reads from and/or writes to.
It exists specifically to prevent the coordination failures documented in
multi-agent-system research (agents losing track of character position,
props, continuity, etc. across stage boundaries).

Status: **v0.8.0 baseline, amended post-review** — all 9 stages have run
end to end once; the human is now reviewing each stage individually and
requesting changes. The `rig` field's shape changed during that review
(see below) even though no stage's `SCHEMA_VERSION` constant was bumped
for it — treat this README, not any single stage's `SCHEMA_VERSION`
string, as the authoritative current shape.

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
(v0.7.0)` (introduces `voice`, `audio`, `lip_sync`),
`[2026-07-10] Stage 08: ffmpeg instead of Remotion, final_cut schema`
(introduces `final_cut`), and
`[2026-07-11] Humanoid archetype: Dark Assassin pre-rendered frames`
(makes `rig.skeleton_path`/`texture_json_path`/`texture_png_path`
optional, adds `rig.frame_paths`), and
`[2026-07-11] Humanoid archetype: full Dark Assassin animation catalog`
(replaces `rig.frame_paths` with `rig.frame_sets`, grows `AnimationType`
from 2 to 13 values), and
`[2026-07-11] Spine skeletal renderer adopted as the humanoid archetype's
rendering path` (adds `rig.spine_skeleton_path`/`spine_atlas_path`/
`spine_texture_path`) for the decision records.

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
        "skeleton_path": "string or null (path to a DragonBones-style skeleton.json -- parts-based rigs only)",
        "texture_json_path": "string or null (texture atlas descriptor -- parts-based rigs only)",
        "texture_png_path": "string or null (texture atlas image -- parts-based rigs only)",
        "preview_path": "string (path to a composed/representative preview PNG for human review)",
        "frame_sets": "dict of {animation name: list of frame paths} or null -- baked frame-sequence rigs (fallback for humanoid, see below)",
        "spine_skeleton_path": "string or null (a real Spine skeleton.json -- live bone-posed rigs only, humanoid archetype's primary path)",
        "spine_atlas_path": "string or null (the matching Spine .atlas)",
        "spine_texture_path": "string or null (the matching, per-character-tinted Spine atlas texture PNG)"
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
          { "character_id": "string (must match a characters[].id)", "animation": "AnimationType -- see below" }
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

A `rig` is one of three shapes, distinguished by which fields are set:
- **Parts-based** (bird archetype): `skeleton_path`/`texture_json_path`/
  `texture_png_path` are set, everything else null. The `skeleton.json`/
  `texture.json` shape is a hand-built minimal subset of the real
  DragonBones format (armature/bone/slot/skin, `SubTexture` rects) — see
  the DragonBones-engine `ARCHITECTURE.md` entry. Stage 05 reads and poses
  these rigs directly in Python/Pillow (not a real DragonBones runtime).
  This archetype only ever supports `"idle"`/`"flap_wings"` (see
  `AnimationType` below) — it has no other baked or posable animations.
- **Live Spine skeleton** (humanoid archetype's primary path):
  `spine_skeleton_path`/`spine_atlas_path`/`spine_texture_path` are set. A
  *real* Spine 2D skeleton (bones, IK constraints, per-vertex weighted
  meshes, keyframed animations) — Stage 05's `spine_rig.py` is a
  from-scratch partial Spine runtime (forward kinematics + two-bone IK +
  linear-blend mesh skinning + per-triangle affine texture warping) that
  poses it live, at `NUM_FRAMES` (8) evenly-spaced times across one loop
  of the classified animation. See the `[2026-07-11] Spine skeletal
  renderer adopted` `ARCHITECTURE.md` entry, including real scope cuts
  (no `deform` timelines, no bezier easing, no IK stretch/compress).
- **Frame-sequence** (humanoid fallback, used if no Spine skeleton is
  present on the rig): `frame_sets` is set (a dict of
  `{animation name: [frame paths]}`, one baked 8-frame loop per supported
  animation). No bones/parts at all — the source asset (Spine-exported)
  already rendered every frame flat, for every animation the pack ships.
  Stage 05 looks up `frame_sets[animation]` (falling back to
  `frame_sets["idle"]` if the classified animation has no baked set) and
  just positions+scales+pastes the frame for the current index — no
  posing. See the `[2026-07-11] Humanoid archetype: Dark Assassin
  pre-rendered frames` and `[2026-07-11] Humanoid archetype: full Dark
  Assassin animation catalog` `ARCHITECTURE.md` entries.

Either way, `preview_path` is a single representative image for human
review (the bind pose for parts-based rigs, the `idle` animation's frame 0
for the other two shapes).

**`AnimationType`** (`CharacterPerformance.animation`) is
`"idle" | "flap_wings" | "walk" | "run" | "attack" | "walk_attack" |
"run_attack" | "jump" | "jump_airborne" | "jump_airborne_attack" |
"jump_land" | "hurt" | "die"`. `flap_wings` is bird-only; every other
non-`idle` value is humanoid-only (enforced in Stage 05's
`parse_animation_choice`, not by the type itself, since pydantic's
`Literal` can't express per-archetype gating). Stage 09's copy of this
type is intentionally a loose `str` rather than a `Literal` (see its
`schema.py` docstring) so the vocabulary can keep growing without that
stage needing to change.

The `environment.layers` list is ordered back-to-front (`sky` → `far` →
`mid` → `ground`); `depth` is a placeholder parallax-speed hint (0.0 =
farthest/slowest, 1.0 = nearest/fastest) for Stage 04 (Cinematography)'s
multiplane camera to use when it pans/zooms — not yet consumed by any
stage.
