# ARCHITECTURE.md — Living Design Decision Log

This file is the single source of truth for *why* the project is built the
way it is. Every entry is appended, never edited/deleted — if a decision is
reversed, add a new entry that says so and references the old one.

Do not skip this file. See Rule 5 in `CLAUDE.md`.

---

## Entry template

```markdown
## [YYYY-MM-DD] <short title>

**Status:** Proposed / Accepted / Superseded by [link to later entry]

**Context:** What prompted this decision.

**Decision:** What was decided.

**Alternatives considered:** What else was on the table, and why not chosen.

**Consequences:** What this affects downstream (other stages, schema, etc.)
```

---

## [PROJECT START] Baseline architecture (from initial planning conversation)

**Status:** Accepted (baseline)

**Context:** Initial research comparing 3D (Blender + MCP + Infinigen) vs 2D
approaches for a code-driven, multi-agent, low-fi/handmade-style animated
film pipeline. 2D was chosen to reduce compute cost and complexity while
keeping full code-level control (no AI-generated video frames).

**Decision:**
- Rigging: DragonBones (free/open) or Spine (free runtime, paid editor) —
  final pick TBD in Stage 02, to be logged here when chosen.
- Environment art: layered 2D assets + multiplane depth, not 3D procedural
  generation.
- Camera: multiplane technique (code-driven pan/zoom/z-order), not a true
  3D camera.
- Final assembly: Remotion (React → MP4), given its existing MCP tooling
  ecosystem.
- Agent crew structure: Script/Story, Character Design, Environment/Art,
  Cinematography, Animation/Performance, Lighting, Audio, Editing, and a
  Director/Orchestrator agent built last — modeled on FilmAgent (SIGGRAPH
  Asia 2024) and AniME (SIGGRAPH Asia 2025) crew-role research, but driving
  deterministic rigs/compositing instead of generative video models.
- Build order: sequential, one stage at a time, human-gated (see CLAUDE.md
  Rule 1 and Rule 4).

**Alternatives considered:**
- Full 3D pipeline (Blender + Blender MCP + Infinigen for environments +
  FilmAgent-style Unity sandbox). Rejected for this project due to compute
  cost (Cycles path tracing) and complexity, though it remains a valid
  fallback if 2D multiplane camera work proves too limiting later.
- AI-generated video per shot (Sora/Veo-style). Rejected per original
  requirement: explicitly avoiding "sloppy" AI-generated video in favor of
  deterministic, code-controlled puppet animation.

**Consequences:**
- All stages must respect the shared scene-state schema (character
  positions, current shot, props, time-of-day, etc.) defined in
  `shared/scene_state_schema/` — this is what prevents the coordination
  failures documented in multi-agent-system failure research.
- Any later decision to swap tools (e.g. Spine instead of DragonBones,
  Motion Canvas instead of Remotion) must get its own dated entry below,
  not a silent edit to this one.

---

## [2026-07-10] Generation backend for Stage 01: local Ollama instead of Claude-authors-directly

**Status:** Accepted

**Context:** The baseline architecture's tech table lists agent orchestration
as "Claude (via Claude Code), MCP tool servers per stage," which implies the
LLM-generative work of each crew role (not just deterministic tool calls) is
done by Claude itself within the session. When building Stage 01 (Script &
Story Agent), the human instead asked to use a locally-run Ollama model for
the actual screenplay/scene-outline generation, starting with a small/basic
model and upgrading later if needed.

**Decision:** Stage 01's `src/generate_story.py` calls a local Ollama server
(`stages/01-script-story/src/ollama_client.py`, a thin REST wrapper) to turn
a human-supplied logline into a structured scene outline + dialogue matching
the scene-state schema. Default model is `llama3.2:3b`, overridable via the
`OLLAMA_MODEL` env var so upgrading to a stronger model later is a config
change, not a code change. Ollama and Python 3.12 were installed on this
machine via `winget` as part of this stage's setup, since neither was
present.

**Alternatives considered:**
- Claude authors the content directly during the Claude Code session (no
  extra moving part, no local install, but not what the human wanted —
  they explicitly want a local/free/swappable model in the loop).
- A hosted LLM API (e.g. Anthropic API called programmatically). Rejected
  for now in favor of a fully local, no-API-key setup; may be revisited if
  Ollama's small models prove insufficient for later stages' creative needs.

**Consequences:**
- Any later stage that needs generative text (not just deterministic tool
  calls) will likely need the same Ollama wrapper. Per Rule 2 in
  `CLAUDE.md`, once a second stage needs it, `ollama_client.py` should be
  promoted from `stages/01-script-story/src/` into `shared/mcp_servers/` (or
  a new `shared/` subfolder) rather than duplicated — that migration is
  itself a future Rule 5 event when it happens.
- Requires Ollama running locally (`ollama serve`) for any real (non-test)
  generation. On this machine, GPU inference crashed with a CUDA/PTX
  toolchain error (`0xc0000409`, driver/CUDA library mismatch); worked
  around by forcing CPU-only inference (`CUDA_VISIBLE_DEVICES=-1`,
  `OLLAMA_LLM_LIBRARY=cpu`, persisted via `setx`). Revisit if this stage
  or later stages need faster (GPU) local inference — likely needs a GPU
  driver / CUDA toolkit update, not a code change.
- Stage 01's test suite mocks the Ollama client for all standalone tests
  (Rule 3); only `tests/test_integration_ollama.py`, skipped by default,
  talks to a real running Ollama server.

---

## [2026-07-10] Scene-state schema finalized (v0.1.0)

**Status:** Accepted

**Context:** `shared/scene_state_schema/README.md` held only a placeholder
shape pending Stage 01, which owns finalizing the first version since it
produces the first data (project, characters, locations, scenes).

**Decision:** Finalized v0.1.0, implemented as pydantic models in
`stages/01-script-story/src/schema.py` and mirrored in
`shared/scene_state_schema/README.md`. Adds typed, discriminated `beats`
within each scene (`action` vs `dialogue`, via a `type` field) instead of
the placeholder's flat `scenes: []`. `shots` and `audio` remain empty arrays
in this version — owned by Stage 04 and Stage 07 respectively.

**Alternatives considered:**
- A single untyped `beats: [...]` shape without a discriminator. Rejected:
  a `type` discriminator makes both LLM-generation prompting and downstream
  parsing (this stage's `parse_scene_state`) unambiguous, and pydantic can
  validate against the correct sub-model directly.

**Consequences:**
- Stage 02 onward must read `characters`/`locations`/`scenes` in this exact
  shape. Any stage that needs to add fields (e.g. camera state, lighting
  mood) must extend this schema with its own dated `ARCHITECTURE.md` entry,
  not a silent edit.
- Pending final human sign-off on Stage 01's sample output per Rule 4 —
  if the human requests structural changes to the sample, this schema may
  still change before Stage 01 is marked complete.

---

## [2026-07-10] Rigging engine: DragonBones

**Status:** Accepted

**Context:** The baseline architecture left this open: "DragonBones
(free/open) or Spine (free runtime, paid editor) — final pick TBD in Stage
02." Stage 02 (Character Design Agent) needed a concrete answer to build
character rigs.

**Decision:** DragonBones. Both its editor and runtime are free/open-source,
with no licensing cost or friction. Its skeleton + texture-atlas format is
plain JSON, so Stage 02 can generate valid rig data in Python with no JS
runtime needed at this stage.

**Alternatives considered:**
- Spine: excellent runtime docs/robustness, industry-standard, but the
  editor (needed for hand-authoring rigs, e.g. if a human artist joins
  later) is paid. Since rigs are currently generated programmatically
  rather than hand-authored, this mostly matters for future human-artist
  workflows, not this stage.

**Consequences:**
- All rig data this stage produces (`stages/02-character-design/assets/
  rig_templates/`, `outputs/rigs/`) uses a hand-built minimal subset of the
  real DragonBones skeleton/atlas JSON shape (armature/bone/slot/skin,
  `SubTexture` rects) — enough to represent a static posed puppet, not yet
  validated against an actual DragonBones runtime. Stage 05 (Animation),
  when it actually loads and poses these rigs, may need to extend or adjust
  this format to match the real DragonBones spec exactly.

---

## [2026-07-10] Rig art source: CC0 assets cut into parts, not DragonBones' own demo assets

**Status:** Accepted

**Context:** Neither Stage 01 nor this repo has any character art, and there
is no artist in the loop. The first idea explored — using DragonBones'
official demo/sample rigs as stand-ins — was rejected after checking: their
license is CC BY-NC-SA 4.0 (non-commercial, share-alike, attribution
required), which would block ever monetizing the film unless swapped out
later; and the actual demo folders are mecha/robot game assets, weapons,
UI elements, and one humanoid fashion character — nothing bird- or
animal-like, so Bernie (the protagonist, a flightless bird) had no matching
asset at all. A search for an openly-licensed pre-rigged (bone-separable)
bird skeleton turned up nothing — free bird assets that exist are flat
sprite-sheet animations, not parts suitable for a skeletal rig.

**Decision:** Built two rig archetype templates from two independently
sourced CC0 (public-domain-dedication) assets, cut/cropped into parts
ourselves:
- **Bird archetype** (Bernie, Chuck): from [Bevouliin Free Flying Bird Game
  Character Sprite Sheets](https://opengameart.org/content/bevouliin-free-flying-bird-game-character-sprite-sheets)
  — one flat frame, bounding-box-cropped into `body` and `wing` parts.
- **Humanoid archetype** (Samantha): from [Free 2D Animated Vector Game
  Character Sprites](https://opengameart.org/content/free-cc0-modular-animated-vector-characters-2d)
  — already part-separated by the source pack; `body`/`head`/`eyes`/`mouth`
  parts auto-cropped to their alpha bounding box (v1 skips hair/hands/feet/
  horns/weapons).

Both sources are CC0 — no attribution legally required, safe for any use
including commercial. Credited anyway in
`stages/02-character-design/assets/CREDITS.md` as good practice.

**Alternatives considered:**
- DragonBones' own demo assets (rejected — see Context above: license +
  semantic mismatch).
- Fully procedural code-drawn shapes (circles/ovals with no source art) —
  the originally-favored fallback before this search; would have avoided
  any image-cropping work but reads as more generic/primitive than actual
  cartoon art.

**Consequences:**
- Bird rig's `body`/`wing` split is a bounding-box crop, not a pixel-precise
  cutout — visible overlap/bleed at the seam. Humanoid rig has no
  arms/legs/hair in v1 (just body/head/eyes/mouth) — a "floating head on a
  small stub" look. Both are placeholder-quality, expected to be refined or
  replaced by a human-art pass later.
- Character Design Agent (`design_characters.py`) currently doesn't
  de-duplicate palette colors across characters in the same film — two
  characters can end up with the same color (observed: Bernie and Samantha
  both got "coral" independently). Not blocking, noted as a known
  limitation.
- Schema amendment: `Character` gains an optional `rig` field
  (`archetype`, `palette` hex, and paths to `skeleton.json`/`texture.json`/
  `texture.png`/`preview.png`). See
  `shared/scene_state_schema/README.md` for the updated shape. Per Rule 2/3,
  Stage 02 keeps its own typed copy of the full scene-state contract
  (`stages/02-character-design/src/schema.py`) rather than importing Stage
  01's — that shared README is the source of truth if per-stage copies ever
  diverge.

---

## [2026-07-10] Environment art: procedural Pillow-drawn layers, not a licensed asset pack

**Status:** Accepted

**Context:** Stage 03 (Environment/Art Agent) needed multiplane background
art for Stage 01's locations (Sky Festival Square, Junkyard). Tried to reuse
a found CraftPix "free cartoon parallax backgrounds" pack; its free
download turned out to be a JS/account-gated page rather than a fetchable
file, and its actual scene themes couldn't be confirmed before hitting that
gate.

**Decision:** Rather than keep asset-hunting (per the Stage 02 experience,
this can burn significant time for an uncertain payoff), switched to
procedural Pillow-drawn depth layers: for each location, Ollama (same local
model/pattern as Stages 01-02) classifies an `archetype` ("village" |
"junkyard"), `is_festive` (bool), and a named color-palette bundle from a
small fixed set (`stages/03-environment-art/src/prompts.py`); deterministic
code (`layer_drawing.py`) then draws four depth layers (`sky`, `far`,
`mid`, `ground`) per archetype — gradient sky, hill/rooftop silhouettes
(+bunting if festive) for village, fence/scrap-pile silhouettes for
junkyard.

**Alternatives considered:**
- The CraftPix pack (rejected — download gate, unconfirmed contents; also
  not CC0, unlike Stage 02's assets, which would have been a slight
  inconsistency in the project's asset-licensing posture).
- A different CC0 background pack (available, but pixel-art styled or
  off-theme — same trade-off flagged during Stage 02 for character art).

**Consequences:**
- No external asset files, no license file to track for this stage — the
  art is fully self-authored code.
- The small local model (`llama3.2:3b`) is not perfectly reliable at this
  classification: an initial real run misclassified "Junkyard" (description
  "a scrap heap on the outskirts of the village") as the `village`
  archetype. Confirmed via 3 repeated calls that `junkyard` is the more
  common/correct answer — this was one-off sampling noise, not a
  systematic prompt defect — and the sample output was regenerated.
  Worth watching if this recurs; may need a stronger model or firmer
  prompt wording later.
- Schema amendment: `Location` gains an optional `environment` field
  (`archetype`, `is_festive`, `palette` dict, ordered `layers` list with
  per-layer `name`/`depth`/`path`, `preview_path`). See
  `shared/scene_state_schema/README.md` for the updated shape.
- The four-layer set has no extra foreground set-dressing props (e.g. a
  lamppost, a market stall, a barrel) — v1 scope, easy to extend later
  without a schema change (just more entries in `layers`).

---

## [2026-07-10] Stage 03/04 "staging" scope split + shot list schema (v0.4.0)

**Status:** Accepted

**Context:** README describes Stage 03 as "backgrounds and staging layout"
and Stage 04 (Cinematography) as "shot list, camera framing." Stage 03
(already approved) only built background art — no character positions.
Camera framing needs *something* to center a "medium"/"close_up" shot on.

**Decision:** Stage 04 owns a minimal placeholder blocking scheme rather
than reopening Stage 03: characters appearing in a scene are evenly spaced
along the location's ground line purely to compute camera-rect centers
(`stages/04-cinematography/src/camera.py::placeholder_mark`) — not real
staging direction (no poses, no meaningful blocking decisions). Top-level
`shots` gains real content: each `Shot` has `shot_type` (`wide`/`medium`/
`close_up`), `focus_character_id`, a `beat_start`/`beat_end` range into the
scene's beats, a placeholder-derived `camera_rect`, and rendered
`preview_path`/`crop_path` images (full background with a red framing
rectangle, and the cropped/scaled "what the camera sees" region).

**Alternatives considered:**
- Reopening Stage 03 to add real character positions before building Stage
  04. Rejected: would require re-approval of an already-signed-off stage
  for a placeholder-quality concern that Stage 04 can resolve on its own
  without touching Stage 03's contract.

**Consequences:**
- `shots[].camera_rect` positions are only as good as the placeholder
  blocking scheme — once Stage 05 (Animation) or a real staging pass exists
  with actual character positions, Stage 04's camera math should be
  revisited to center on real blocking instead of evenly-spaced marks.
- **Path convention clarified** (this was an undocumented implicit
  contract that caused a real bug during this stage's build): any path
  embedded in `scene_state.json` (e.g. `rig.texture_png_path`,
  `environment.preview_path`) is relative to the *producing* stage's own
  root folder, not to whatever directory a later stage runs from. Every
  stage so far writes `outputs/scene_state.json` from its own root and
  stores paths like `outputs/...` accordingly. Consuming stages must
  resolve embedded paths against that producing stage's root — Stage 04's
  `build_shot_list.py` takes an explicit `--base-dir` for this (defaults to
  the input file's own directory, which is wrong for real pipeline runs
  where `scene_state.json` lives in a stage's `outputs/` subfolder — pass
  `--base-dir <that stage's root>` explicitly). Documented in
  `shared/scene_state_schema/README.md`.
- Small local model (`llama3.2:3b`) reliability note: shot-breakdown JSON
  needed prompt hardening (explicit "never reuse a beat index," an inline
  worked example, explicit anti-numeric-ID warning) and a higher retry
  budget (8 attempts, up from 3) to reliably produce valid, gap-free,
  non-overlapping beat coverage. Even with that, this is a recurring
  pattern with this small model across Stages 03-04 — worth reconsidering
  a stronger model if later stages hit the same wall harder.

---

## [2026-07-10] Stage 05: rig posing/compositing approach + performance schema (v0.5.0)

**Status:** Accepted

**Context:** Stage 05 (Animation/Performance) is the first stage to
actually pose the DragonBones-style rigs from Stage 02, inside the
backgrounds from Stage 03, using the shot framing from Stage 04.

**Decision:**
- Animation vocabulary limited to `"idle"` (a small vertical sine bob,
  works for any rig) and `"flap_wings"` (bird archetype only — rotates the
  `wing` part around its own image center, since Stage 02's rigs don't
  carry a joint pivot). Gesture-based performances (wave, point) aren't
  possible without extending the humanoid rig with arm bones — deferred,
  matching Stage 02's own note that Stage 05 could extend the skeleton
  "if/when it needs more articulation."
- Ollama classifies each character's animation **once per scene** (not per
  shot) — the *rendered output* is still per-shot (each shot gets its own
  cropped, framed 8-frame loop + GIF), but the creative choice is made at
  scene granularity since finer per-shot variation isn't meaningfully
  expressible at this rig fidelity yet.
- Full-canvas animation frames (8 per scene) are rendered once per scene
  (background + every scene character posed via the same placeholder
  ground marks Stage 04 used, own copy of that logic per Rule 2/3), then
  cropped per-shot using each shot's existing `camera_rect` — guarantees a
  character's position is consistent across all shots of the same scene.
- Schema amendment: `Shot` gains an optional `performance` field:
  `{"characters": [{"character_id", "animation": "idle"|"flap_wings"}],
  "frame_paths": [...], "gif_path": "..."}`.

**Alternatives considered:**
- Per-shot (not per-scene) animation classification — rejected for now as
  more Ollama calls for a distinction the current rig can't really express
  yet; can be revisited if/when rigs gain more articulation.

**Consequences:**
- **Multi-base-dir friction, as anticipated when scoping this stage**:
  Stage 05 needs THREE directories to resolve embedded paths correctly —
  `--character-assets-dir` (Stage 02 root, for `rig.*` paths),
  `--environment-assets-dir` (Stage 03 root, for `environment.*` paths),
  and implicitly Stage 04's own root (where `--input` lives, for the
  `shots[]` this stage reads but doesn't need to dereference). This is
  three explicit CLI flags now, up from Stage 04's one. **Flagging for a
  real fix**: a future stage (or a dedicated pass) should consider
  normalizing all embedded paths to absolute at the point a stage first
  reads them, so this stops compounding for Stage 06 onward.
- The wing-rotation approximation (rotating around image center, no true
  joint pivot) produces a visible small seam/gap at the wing-body join
  mid-flap — cosmetic, consistent with the "placeholder, refine later"
  status of Stage 02's rigs.
- `posing.py`'s character scale (`CHARACTER_TARGET_HEIGHT=130px`) and
  ground-anchor convention (bbox bottom = placeholder mark) are new
  constants nothing downstream depends on yet; Stage 06 (Lighting) reads
  these same composited frames as-is.

---

## [2026-07-10] Stage 06: lighting/color-grade presets + schema (v0.6.0)

**Status:** Accepted

**Context:** Stage 06 (Lighting) applies a color-grade/mood compositing
pass over Stage 05's already-composited performance frames — README's tech
table specifies "Compositing (color grade, gradient overlays) — no physics
sim," so this stage does no new rig posing or camera geometry.

**Decision:** A fixed vocabulary of four presets (`bright_day`,
`golden_hour`, `overcast`, `moody_dusk`), each a tint-overlay + brightness/
contrast adjustment (`ImageEnhance`), with `moody_dusk` also applying a
radial vignette (a small resized gradient mask, cheap to generate).
Ollama classifies **once per scene** (same granularity precedent as Stage
05), given the scene summary + its location's `environment.archetype`/
`is_festive`; deterministic code applies the chosen preset to every one of
that scene's shots' 8 performance frames. Schema amendment: `Shot` gains
an optional `lighting` field: `{"preset", "frame_paths", "gif_path"}`,
layered on top of (not replacing) Stage 05's `performance` frames.

**Simpler base-dir story than Stage 05**: this stage only reads paths
Stage 05 itself wrote, and Stage 05's output file IS this stage's
`--input`, so the `input_path.parent.parent` default actually resolves
correctly here (unlike Stage 04, which hit a real bug assuming this same
pattern held for a *different* stage's paths). Confirms the general
principle: that inference is only safe when `--input` and the paths being
resolved were written by the *same* producing stage.

**Alternatives considered:**
- Per-shot lighting classification — rejected for the same reason Stage 05
  classified animation per-scene: a scene's mood is consistent throughout
  in this simple pipeline, and per-shot lighting shifts aren't part of the
  current story.

**Consequences:**
- Verified the grading engine visually on a real frame (not just unit
  tests): `moody_dusk` and `overcast` both produce clearly distinct,
  correctly-toned looks (checked manually, scratch files discarded —
  not part of any stage's committed output).
- **Real generation used `bright_day` for all three scenes**, including
  the junkyard workshop scene (arguably a better fit for `overcast`) —
  the small local model (`llama3.2:3b`) defaulted to the same "safe"
  choice every time rather than differentiating. Not a code bug (manual
  testing confirms the model *can* pick other presets), but a real
  quality/variety gap worth watching — same recurring small-model
  reliability theme as Stages 03-05.

---

## [2026-07-10] Stage 07: TTS engine, lip-sync scope, and audio schema (v0.7.0)

**Status:** Accepted

**Context:** Stage 07 (Audio) covers voice/TTS, lip sync, and music/SFX.
README's tech table named ChatTTS for voice and LipKit/Rhubarb-style tools
for lip sync. Before building, checked feasibility against what already
exists: neither rig archetype supports real lip sync (bird has no
separate mouth/beak part at all; humanoid has one static mouth image, no
open/closed variants), and ChatTTS is a heavy neural-TTS dependency
(torch + a model download) similar in cost to the Ollama setup.

**Decision:**
1. **TTS: Windows SAPI via `pyttsx3`**, not ChatTTS. Verified directly on
   this machine before committing (generated a real 2.29s WAV file, two
   built-in voices — David, Zira). Fully offline, zero licensing
   question, same "simple/free/local" reasoning as the Ollama and
   DragonBones decisions. **Bird-character voices are pitch-shifted up**
   (human feedback after first reviewing this stage's output: bird
   characters shouldn't sound identical to humanoid ones): a naive
   "chipmunk" technique (`tts.pitch_shift_up`) replays the same generated
   samples at 1.3x the framerate — faster and higher-pitched, no new
   dependency, no actual waveform resampling needed. Applied only to
   characters whose `rig.archetype == "bird"`.
2. **Lip sync: crude amplitude-driven mouth-indicator overlay, humanoid
   only.** Rather than redoing Stage 05's full rig-compositing pipeline
   to physically rescale the mouth part, a small dark ellipse is drawn at
   the humanoid mouth's computed on-screen position (reusing Stage 04/05's
   placeholder-mark + camera_rect crop-transform math, but only reading
   rig *metadata* — skeleton.json + texture.json — not the texture image),
   sized by the dialogue audio's RMS amplitude envelope. Not phoneme-
   accurate; a LipKit/Rhubarb-style proxy at best. Birds get voice audio
   but no visual lip sync — the rig has nothing to animate for a mouth.
3. **Music/SFX: procedural SFX only, no music track.** A self-synthesized
   "whoosh" (`wave` + `math`, sine sweep + light noise under a rise-fall
   envelope) attached to any shot whose performance includes a
   `flap_wings` character — directly motivated by existing Stage 05 data,
   zero licensing risk. No background score in v1.

**Schema amendment**: `Character` gains an optional `voice` field
(`voice_id`: "david"|"zira", `rate`: "slow"|"normal"|"fast"), classified
once per character (a voice is a character trait, consistent for the
whole film — broader granularity than Stage 05/06's per-scene choices).
The **top-level `audio` list** (reserved since Stage 01's baseline schema,
never populated until now) is populated with `AudioCue` entries — both
`"dialogue"` (one per spoken beat, tagged with `scene_id`/`shot_id`/
`beat_index`/`character_id`) and `"sfx"` (tagged with `scene_id`/`shot_id`/
`name`). `Shot` gains a `lip_sync` field (`frame_paths`/`gif_path`) for
the visual overlay layer, layered on top of Stage 06's `lighting` frames.

**Alternatives considered:**
- ChatTTS (rejected — heavier setup, untested, no clear quality need for
  this project's placeholder stage yet).
- Full rig re-compositing to physically animate the mouth part (rejected
  — redoes most of Stage 05's `rig_loader`/`posing` work for a still-crude
  result; the metadata-only position approach gets a comparable visual
  effect far more cheaply).
- Sourcing CC0 background music (rejected — same asset-hunting time cost
  seen in Stages 02-03, for a nice-to-have rather than this stage's core
  deliverable).

**Consequences:**
- Verified the mouth-overlay result visually on real generated output:
  the indicator lands correctly at the humanoid character's face and
  visibly pulses between frames — works better in practice than the
  "crude" label might suggest, for a same-position-every-scene static rig.
- At most one speaker's mouth is animated per shot even if a shot's beat
  range somehow covered two different speakers' lines (`v1` simplification
  — current shot list never actually produces this, each shot covers at
  most one dialogue beat in the real data, but the code takes the first
  covered cue if it ever did).
- `pyttsx3`/SAPI is a per-machine OS capability (voices, exact audio
  timing) — regenerating on a different Windows install (or non-Windows
  OS entirely) may produce different-sounding or unavailable voices.
  Documented as a known limitation, not fixed now.

---

## [2026-07-10] Stage 08: ffmpeg instead of Remotion, final_cut schema

**Status:** Accepted

**Context:** Stage 08 (Editing) assembles all rendered shots + audio into
a final cut. README specifies Remotion (React → MP4). This stage's actual
job — stitch existing frame-sequence GIFs (Stage 07's `lip_sync` layer) +
WAV audio into one MP4, hard cuts only, no compositions/transitions/text
— doesn't need Remotion's strengths. Neither Remotion (Node.js/npm/React/
headless-Chromium) nor ffmpeg was installed on this machine; verified
ffmpeg's availability via winget before committing.

**Decision:** ffmpeg directly, orchestrated from Python
(`ffmpeg_utils.py`). Per shot: gather its dialogue/SFX cues from the
top-level `audio` list, build one audio track (silence via `anullsrc` if
none, direct copy if one cue, `amix` filter if multiple), loop the shot's
`lip_sync.gif_path` indefinitely, scale+letterbox to a common `640x480`
canvas (shots have different aspect ratios depending on `shot_type` —
wide/medium/close_up — so re-encoding to one canvas is required before
concatenation, not a stream copy), cut to the audio track's length via
`-shortest`. Final assembly concatenates all shot clips (scenes in story
order, shots by `.order`) via ffmpeg's concat demuxer — safe to stream-copy
at that step since every clip now shares identical encoding/dimensions.
Schema amendment: top-level `final_cut` field (`video_path`,
`duration_seconds`, `fps`, `canvas_size`).

**No Ollama used in this stage** — deliberate. Assembling exactly the
shots Stage 04 already ordered, as hard cuts, is the one correct default
for an automated assembly cut (Rule 7's "only skip options when there's
genuinely one correct way" carve-out); fancier transitions would need real
`xfade` timing work this project doesn't need yet.

**Alternatives considered:**
- Remotion (rejected for now — heavier setup for a job that's currently
  pure stitching; would pay off if a future stage wants richer
  compositing/text/transitions Remotion is actually good at).

**Consequences:**
- Verified end-to-end on real Stage 07 output: `final_cut.mp4`, 18.7s,
  640x480, h264/aac, all 8 shots across 3 scenes concatenated with
  matching audio (dialogue, silence, or mixed dialogue+SFX per shot as
  appropriate).
- `editing.md`'s per-shot links still show Stage 04's `crop_path` values
  unresolved (relative to Stage 04's root, not Stage 08's) — a cosmetic
  documentation issue, not a functional one; `final_cut.mp4` itself is
  correct. Noted as a known limitation rather than adding another
  asset-base-dir just for markdown link display.
- Continues the same explicit-CLI-flag path-resolution pattern as Stages
  04-07 (`--assets-dir`, defaulting correctly here since `--input` is
  Stage 07's own output file).

---

## [2026-07-10] Stage 09: orchestration scope + Ollama timeout fix

**Status:** Accepted

**Context:** Stage 09 (Director/Orchestrator) is built last per Rule 1 —
it coordinates Stages 01-08, which must all exist first. README describes
this stage as also "makes final calls when other agents disagree."

**Decision — honest scope match, not a missed feature:** the pipeline
actually built is strictly sequential: each stage runs once,
deterministically, and the human reviews its one output before the next
stage starts. There is no point where two agents produce conflicting
proposals needing arbitration, so Stage 09 implements **no conflict-
resolution mechanism** — there is nothing for it to resolve. What it does
instead: (1) centralizes the exact CLI argv/asset-base-dir wiring for
Stages 01-08 in one file (`pipeline.py`), which a human previously had to
reconstruct by hand from each stage's own `STAGE.md`; (2) after a full run
completes, asks Ollama for a short director's summary of the finished
film — the one genuine synthesis task in this stage, keeping it an
"Agent" rather than pure orchestration code.

**Real bug found and fixed during this stage's end-to-end verification**:
running the full pipeline for real (regenerating a fresh film, "The
Skybound Outcast," to prove the orchestration actually works, not just
unit-tested with mocked subprocesses) hit a real failure — Stage 01's
full story-generation prompt took ~133 seconds on this machine's CPU-only
Ollama inference, just over `OllamaClient`'s 120-second default timeout,
causing 3/3 retry attempts to fail identically (not random flakiness).
**Fixed by bumping the default timeout from 120s to 300s in every stage's
own `ollama_client.py` copy** (Stages 01-07 and 09 all carry independent
copies per Rule 2/3, so all eight needed the same edit). Confirmed via a
full pipeline rerun afterward — all 8 stages succeeded.

**Alternatives considered:**
- A real conflict-arbitration system (e.g. running a stage's decision
  twice and having Stage 09 pick between them). Rejected as unbuilt scope
  creep — nothing in this pipeline currently produces competing proposals
  to arbitrate between.

**Consequences:**
- Running the full pipeline through Stage 09 regenerates every upstream
  stage's outputs from scratch — since Rule 6 forbids commits, there is no
  git-based recovery if a human wants to keep a specific prior generation.
  Backed up all 8 stages' existing approved outputs to
  `_pre_stage09_backup_<timestamp>/` (outside any stage folder) before
  running this verification, precisely because of that risk. Worth a
  human decision each time before a full regenerate: back up first, or
  accept the prior outputs are gone.
- The 300s Ollama timeout is still a hardcoded default tuned to this
  machine's current (CPU-only) inference speed — a faster machine or GPU
  inference wouldn't need it, and an even slower one might still hit it.
  Worth revisiting if Ollama backend/model ever changes (see the
  Stage 01 entry on the original CUDA/GPU crash workaround).
