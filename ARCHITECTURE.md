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

---

## [2026-07-11] Post-review pass: revisiting Stages 02/05 with human feedback

**Status:** Accepted

**Context:** After the full 9-stage pipeline was built and run end-to-end,
the human began reviewing each stage individually and requested changes,
starting with Stage 02 (Character Design). Per Rule 1, an already-approved
stage normally isn't reopened without explicit human direction — that
direction is this conversation itself, so the following entries log real
Rule 1/5 events rather than silent edits.

Two independent asks: (1) make the humanoid rig more dynamic using more of
the already-approved CC0 pack's unused parts, and (2) find a more
articulated free rig for the bird archetype. Both were researched
extensively; what actually shipped differs from both the original ask and
the first attempt, documented in the entries below.

---

## [2026-07-11] DragonBones mecha rig attempt for bird archetype: reverted

**Status:** Superseded (reverted to the original Bevouliin 2-part bird rig,
see the `[2026-07-10] Rig art source` entry, which stands as the current
bird archetype decision again)

**Context:** Searched extensively for a free, articulated, permissively-
licensed bird/animal rig to replace the 2-part Bevouliin bird (OpenGameArt,
itch.io rigged/CC0/animal tags, Kenney's Animal Pack — flat images only,
spinemation, DragonBones' own `Demos` repo). Nothing both free and
bird-shaped with real articulation turned up. Human explicitly directed
reusing DragonBones' own mecha demo rig anyway, for testing purposes,
overriding the licensing (CC BY-NC-SA 4.0, non-commercial) and shape-fit
(robot, not bird) concerns raised twice.

A real technical wrinkle, independent of licensing: DragonBones' `Demos`
GitHub repo only contains `.dbproj` files — DragonBones Pro's proprietary
*binary editor* project format, unusable without the desktop editor app.
The actually-usable exported runtime files were found in `DragonBonesJS`'s
own Pixi demo resources instead (`mecha_1004d_show_{ske,tex}.json` +
`_tex.png`) — a real 17-bone hierarchical skeleton (`shoulder→forearm→
hand`, `pelvis→chest→thigh→calf→foot`) with genuine rotation (`skX`/`skY`)
and scale per bone, fundamentally unlike every other rig in this project
(flat, translation-only, single shared-canvas-coordinate parts).

**Decision:** Built a new hierarchical 2D affine-transform compositor
(`stages/05-animation-performance/src/hierarchical_rig.py`) to render it —
composing each bone's world transform through its parent chain. **The
render came out visibly broken** (parts scattered, not assembled into a
coherent pose). Diagnosed and ruled out the obvious cause (some
DragonBones exports need the animation's frame-0 applied as a correction
on top of the base skeleton) — this rig's own animation deltas are all
tiny (sub-degree idle wobble), so that wasn't it. The base skeleton's own
rotation values are just very large for several bones (e.g. pelvis ≈ -91°,
chest ≈ +178°), and composing them the standard way produces the broken
render. Getting this exactly right would mean reverse-engineering
DragonBones' precise transform/skew semantics from their runtime source —
open-ended, no guaranteed payoff. Presented this to the human, who
redirected to a different asset entirely (see the Dark Assassin entry
below) rather than continuing to invest in this path.

**Alternatives considered:**
- Keep debugging the transform math (open-ended, human declined).
- Ship a cruder approximation ignoring bone rotation entirely (translation
  composition only) — superseded before being attempted, once the Dark
  Assassin pack was provided as a better option for the *humanoid*
  archetype specifically (this entry's rig was always bird-only).

**Consequences:**
- `stages/05-animation-performance/src/hierarchical_rig.py` was deleted
  (fully unused, no half-finished code left behind) after being
  superseded — this entry is the record of that work, per Rule 1's
  "log the change per Rule 5 regardless of outcome."
- `stages/02-character-design/src/build_bird_rig_template.py` was
  reverted to the Bevouliin-crop implementation.
- `stages/02-character-design/assets/source/mecha_bird/` (the vendored
  mecha runtime files) is left on disk, unused, in case of a future
  revisit with more time budget.
- Bird archetype improvement remains a genuinely open follow-up — the
  original fallback recommendation (cut a leg region out of the same
  Bevouliin bird image, same technique already used for the wing) was
  never implemented in this pass; still on the table.

---

## [2026-07-11] Humanoid archetype: Dark Assassin pre-rendered frames

**Status:** Accepted (supersedes the humanoid half of
`[2026-07-10] Rig art source: CC0 assets cut into parts...`)

**Context:** While the bird-rig search above was underway, the human
provided a purchased asset pack (`DarkAssassinAnimations.zip`, placed
directly in `stages/02-character-design/assets/`) and asked for it to be
integrated. It's a Spine-exported hooded/cloaked character with **12
animations already rendered out as flat PNG frame sequences** (idle: 81
frames, walk: 38, run: 18, attack, die, hurt, jump variants, etc.) — no
skeleton/bone data needed at all, since Spine already composited every
frame. Clarified with the human which archetype this should replace
(bird, given the original struggle, or humanoid, since it's actually
human-shaped) — human chose **humanoid**, replacing the CC0 modular
vector pack's floating-head-with-hands-and-feet rig (itself only just
built earlier the same day per the `[2026-07-11] Post-review pass` note
above).

**Decision:** Vendored 8 frames evenly resampled from the 81-frame `idle`
sequence, cropped to their *shared union* bounding box (not each frame's
own — an individual per-frame crop would introduce jitter, since the
character's silhouette shifts slightly frame to frame as part of the idle
breathing motion). `build_humanoid_rig_template.py` no longer composes
parts from a skeleton/atlas at all for this archetype — it just prepares
N whole-character frame images directly.

This is the **first genuinely different rig shape** in the project (every
other rig — bird, and the original humanoid — is parts-on-a-shared atlas
with a skeleton.json/texture.json). Schema amendment (Rule 5):
`CharacterRig.skeleton_path`/`texture_json_path`/`texture_png_path` all
became optional (`= None`), and a new optional `frame_paths: list[str]`
field was added, set only for pre-rendered frame-sequence rigs. Updated
identically across all 8 stages' `schema.py` copies (02-09) — required
even though only Stages 02 and 05 currently *use* `frame_paths`, because
every stage's `SceneState.model_dump()` round-trips the full `characters`
list, and pydantic v2 silently drops fields a model doesn't know about on
re-serialization — a stage with a stale schema copy would have quietly
deleted `frame_paths` the moment it re-saved `scene_state.json`.

Stage 05 (`build_performance.py`/`posing.py`) gained a second rendering
path: `paste_frame_character` (position+scale+paste a whole pre-rendered
frame, no parts) alongside the existing `paste_character` (parts-based).
`compose_scene_frame` was refactored to take a list of `functools.partial`
callables rather than typed tuples, so it can dispatch per-character
without knowing which rig style each one is — **this required calling
each callable with `frame_index` as a keyword, not positionally**: with
different subsets of each function's parameters pre-bound via `partial`
keywords, a positionally-supplied `frame_index` can land on a different
parameter depending on the target function's signature (a real bug caught
before shipping — see `posing.py`'s `compose_scene_frame` docstring).

Only `idle` is used (the archetype's only available animation per Stage
05's existing prompt logic, unchanged) — this asset has no wing/flap
equivalent and wasn't purchased for that purpose anyway.

**Alternatives considered:**
- Using this pack for the bird archetype instead (human's first framing
  of the question) — rejected once clarified: it's humanoid-shaped, fits
  Samantha/Pebbles-equivalent naturally, doesn't solve the bird problem.
- Adding it as a third archetype rather than replacing humanoid — rejected
  as unnecessary scope for what's currently a straight replacement.

**Consequences:**
- **Different license posture than every other asset so far**: this pack
  is a paid, commercial-use-licensed product (not CC0). Documented
  prominently in `assets/CREDITS.md` since it changes the answer to "can
  this project's assets be used commercially" from "yes, freely" to "yes,
  but one asset has purchase/redistribution terms to honor."
  Redistribution/resale of the raw asset files is prohibited by that
  license — fine for our use (compositing tinted derivatives into a film),
  but means this project's `assets/` folder shouldn't be redistributed
  as-is to third parties.
- The CC0 modular vector pack (hands/feet/hair extension) is now unused
  dead weight in `assets/source/cc0_modular_pack/` and
  `assets/rig_templates/` history — left on disk rather than deleted, in
  case of a future revert.
- Verified visually on the real film's data: Pebbles Rat (the story's
  tinkerer character) renders correctly — properly scaled, anchored feet-
  down on the ground line, with a subtle idle sway visible between frames.
  Full regeneration re-run through Stages 03→04→05 to propagate the new
  character data (Stage 03/04 don't use character rigs directly but pass
  the `characters` list through unchanged, so stale cached outputs would
  have kept referencing the old rig).

## [2026-07-11] Humanoid archetype: full Dark Assassin animation catalog

**Context:** after reviewing the `idle`-only Dark Assassin integration
above, the human asked what other animations the pack offers, then asked
to wire in the whole catalog rather than just `idle`. The pack ships 12
named animations as pre-rendered `Frames/<name>/` PNG sequences: `idle`,
`walk`, `run`, `attack`, `walk_attack`, `run_attack`, `jump`,
`jump_airborne`, `jump_airborne_attack`, `jump_land`, `hurt`, `die`.

**Decision:** vendor all 12 (not just `idle`) using the same "evenly
sample 8 frames, crop to union bbox" approach already used for `idle`
(`stages/02-character-design/src/build_humanoid_rig_template.py`), fed by
a new one-time extraction script,
`src/vendor_dark_assassin_frames.py`, that reads the 8 samples per
animation directly out of `assets/DarkAssassinAnimations.zip` (all 12
native frame counts are ≥ 8, so this generalizes cleanly — no
special-casing needed). Crop boxes are computed independently per
animation (not one shared box across all 12) since compositing already
anchors every frame's bottom-center to the ground mark regardless of crop
size, so this doesn't cause misalignment between animations.

**Schema amendment (Rule 5):** `CharacterRig.frame_paths` (a flat
`list[str]`, holding only `idle`'s 8 frames) is replaced with
`frame_sets: Optional[dict[str, list[str]]] = None`, keyed by animation
name — e.g. `{"idle": [...], "walk": [...], ...}`. Since `frame_paths` was
introduced this same session and never reviewed/shipped, this is a clean
replace, not a deprecation — updated identically across all 8 stages'
`schema.py` copies (02-09), same reasoning as the pydantic-v2
silent-field-drop hazard noted in the entry above. `manifest.json` in the
humanoid template dir changed shape to match:
`{"animations": {"idle": [...], ...}, "source": "..."}` (was
`{"frame_paths": [...], "source": "..."}`).

`AnimationType` (`stages/{05,06,07,08}/src/schema.py`; Stage 09's copy is
already a loose `str`) grew from `Literal["idle", "flap_wings"]` to all 13
values. Stage 05's `build_performance.py` gating logic
(`parse_animation_choice`) now enforces the inverse split explicitly:
`flap_wings` is bird-only (unchanged), and every other non-`idle` value is
humanoid-only — a bird rig has no `frame_sets` at all, so nothing in that
list would render for it anyway, but the gating still catches a
misclassification early with a clear error rather than a silent no-op.
The classification prompt (`prompts.py`) was extended with one-line
guidance per animation (movement → walk/run, conflict → attack, setback →
hurt, triumph → jump, tragedy → die) so the LLM has a real basis to choose
non-idle animations, not just an enumerated list.

`render_scene_frames` now selects `character.rig.frame_sets.get(animation,
frame_sets["idle"])` — the fallback to `idle` covers the case where a
classified animation has no baked set for a given rig (shouldn't happen
for the current all-12-baked humanoid template, but keeps the code
defensive against a future rig that only bakes a subset).

**Consequences:**
- `stages/07-audio/src/build_audio.py`'s hardcoded `animation ==
  "flap_wings"` whoosh-SFX trigger is unaffected but now clearly
  incomplete — none of the 11 new animations trigger any SFX. Left as a
  known follow-up for Stage 07's own review round (out of scope here) —
  `attack`/`hurt`/`die` are the obvious future SFX candidates.
- Regenerating a character's rig now tints 12 animations × 8 frames (96
  images) instead of 8 — `design_characters.py`'s humanoid path is
  noticeably slower (~75s for the real film's single humanoid character in
  the standalone test suite) but still well within acceptable bounds for a
  one-shot per-character build step.
- Verified on the real film's data: re-ran Stages 02→03→04→05 end to end;
  the real Ollama classifier chose `"walk"` (not `"idle"`) for Pebbles Rat
  in the `grog_meets_pebbles` scene, and the rendered frame shows a
  genuinely different walking pose (raised leg) rather than the static
  idle stance — confirms the per-animation frame-set selection actually
  works, not just that it parses.

## [2026-07-11] Experimental Spine skeletal renderer for the humanoid rig: succeeded, later adopted (see follow-up entry below)

**Context:** the human separately asked to attempt a real Spine-format
skeletal renderer using the Dark Assassin pack's actual bone-rig source
(`Animation/DarkAssassin.{json,atlas,png}` + 31 part images), as a more
flexible alternative to the baked `frame_sets` approach above, explicitly
accepting the risk given how the DragonBones mecha rig attempt (same
category of problem) had gone. Before writing any renderer code, the
skeleton data was inspected and found to be substantially harder than
originally scoped: **4 IK constraints** (both legs, both arms — limbs are
solved via inverse kinematics against a moving target bone, not simple FK
rotation) and **all 23 attachments are per-vertex weighted meshes**, not
rigid image quads (some blended across 2+ bones, e.g. `body`). This was
flagged back to the human before proceeding (bigger scope than pitched),
who chose to attempt it anyway.

**What was built** (`stages/05-animation-performance/src/spine_atlas.py` +
`spine_rig.py`, vendored source in
`stages/02-character-design/assets/source/dark_assassin_spine/`):
- `spine_atlas.py`: parses the libgdx/Spine `.atlas` text format and
  reconstructs each packed region's original (un-rotated, un-trimmed)
  image — validated in isolation first (extracted `hood`/`body`/`eyes`/
  `collar` and visually confirmed correct orientation) before touching
  skeleton logic, to isolate that risk axis from the harder animation math.
- `spine_rig.py`: bone hierarchy + forward-kinematics world-transform
  composition (Spine's actual `a,b,c,d,worldX,worldY` bone-matrix formula,
  not the naive rotate-only approach that failed for the DragonBones
  mecha rig); a two-bone IK solver (law-of-cosines, matching Spine's
  bend-direction convention) run in a second pass after an initial FK-only
  pass supplies target/parent positions; per-vertex linear-blend mesh
  skinning; per-triangle affine texture warping (3-point source→dest
  correspondence, inverted for PIL's `Image.transform(..., AFFINE)`) with
  a polygon alpha mask, in slot draw order.
- Animation keyframe evaluation is linear-interpolation only (Spine's
  bezier easing curves are ignored) and keyframe values are correctly
  treated as **deltas/factors added to setup pose** (rotate/translate/
  shear are additive, scale is multiplicative) — confirmed empirically
  from the actual keyframe data before assuming this, since getting it
  backwards would have silently produced a wrong-but-plausible-looking
  pose.
- **Deliberately not implemented** (scope cut): `deform` timelines (minor
  manual per-vertex tweaks, e.g. a collar wrinkle), animated IK `mix`/
  `bendPositive` (only static/setup IK parameters are used — the real
  `idle`/`walk`/`Attack` animations only animate IK *target* bone
  position, not the constraint parameters themselves, so this cut cost
  nothing for the animations checked), and IK `stretch`/`compress`.

**Validation:** rendered the `idle` animation at t=0 and compared directly
against the pack's own official pre-rendered reference frame
(`Frames/idle/..._00.png`) — hood, glowing eyes, arm/hand/leg placement,
and even the cape straps (initially missed in a first glance since they're
subtle at full-image scale, confirmed present on a zoomed crop) all match
closely. Also rendered `walk` (t=0 and t=0.4s) and `Attack` (t=0.3s) —
both produce coherent, plausible, clearly-different-from-idle poses (a
walking stride, a weapon-swing lunge), not scattered/broken geometry like
the DragonBones mecha attempt. Minor visible artifacts remain (a small
gap/z-fighting at the neck-hood boundary in some walk poses) but nothing
resembling the earlier failure mode.

**Status at this point: experimental success, not yet wired into the
shipped pipeline.** Per Rule 7, this was presented to the human as a
choice against the already-working `frame_sets` approach (Part 1 above) —
keep `frame_sets` only, adopt live Spine posing, or keep both with Spine
unwired as a research spike. See the follow-up entry immediately below
for the human's choice and what shipping it required.

## [2026-07-11] Spine skeletal renderer adopted as the humanoid archetype's rendering path

**Decision:** human chose to adopt live Spine posing as Stage 05's
primary rendering path for the humanoid archetype, superseding
`frame_sets` playback (which remains as a fallback — see below) as the
default. This is a real production adoption, not just a validated
experiment, so several things the experimental entry above left open had
to be closed out first:

1. **Bug found by writing tests (Rule 3 paid off immediately):** the
   two-bone IK solver's original formula computed bone2's world rotation
   via a `180° - angle_B` law-of-cosines term with the *same* bend sign as
   bone1, which is wrong — a hand-derived unit test (`upper`+`lower` bones,
   target exactly reachable in a bent configuration) caught the tip
   landing nowhere near the target. Rewrote to a simpler, provably-correct
   construction: solve bone1's angle via law of cosines (unchanged), then
   point bone2 *directly at the target* — since bone1's angle was chosen
   specifically to make the remaining distance from the joint to the
   target exactly equal `len2` (a law-of-cosines identity), this is exact
   by construction with no separate sign convention to get wrong. The
   straight-reach case (which happened to already work by coincidence) and
   the real film's rendered poses were re-verified visually after the fix
   — no regression, and the bent-limb cases are now provably correct
   rather than coincidentally close.
2. **Schema amendment (Rule 5):** `CharacterRig` gained
   `spine_skeleton_path`, `spine_atlas_path`, `spine_texture_path` (all
   `Optional[str] = None`) across all 8 stages' `schema.py` copies.
   `frame_sets` was **not** removed — `render_scene_frames` now checks
   `spine_skeleton_path` first and only falls back to `frame_sets` if it's
   unset, so a rig with no Spine reference (or a future non-Spine
   frame-sequence asset) still works.
3. **Stage 02**: new `build_humanoid_spine_template.py` stages the raw
   Spine source (`skeleton.json`/`atlas.txt`/`texture.png`, copied
   verbatim except the texture) as a template; `design_characters.py`
   copies the skeleton/atlas data files as-is (they're not
   character-specific) and tints only the atlas texture PNG per character,
   the same tint step already used for the bird archetype's texture atlas.
4. **Stage 05**: `render_spine_frames()` (new) loads the character's
   skeleton/atlas/texture, computes `NUM_FRAMES` (8) evenly-spaced poses
   across one loop of the classified animation (mapping our lowercase
   `"attack"` to the skeleton's own `"Attack"` clip name — the one
   animation whose authored name didn't match our vocabulary), and renders
   each via `spine_rig.render_pose`. The resulting frames feed into the
   *same* `paste_frame_character` compositor already used for `frame_sets`
   — no changes needed there, since both paths ultimately produce a plain
   list of whole-character `PIL.Image`s.
5. **Real test coverage added** (`tests/test_spine_atlas.py`,
   `tests/test_spine_rig.py`): atlas parsing and rotated/trimmed region
   reconstruction against a synthetic fixture; bone world-transform
   composition; animated-delta evaluation; the two-bone IK solver against
   both a straight-reach and a bent-reach hand-computed case (this is what
   caught the bug above); a `render_pose` smoke test asserting mesh pixels
   land at the expected canvas location. Plus one `build_performance.py`
   test confirming `render_scene_frames` prefers the Spine path over
   `frame_sets` when both are present on a rig.

**Consequences:**
- Real end-to-end regeneration (Stages 02→03→04→05 on the actual film):
  ~38s total for Stage 05's full run (3 scenes, 6 shots, 8 frames each) —
  acceptable for a batch pipeline, not fast. Per-triangle PIL affine
  warping across 23 meshes × several hundred triangles total per frame is
  the likely cost driver if this ever needs to be faster.
- Still-open scope cuts from the experimental entry remain true in
  production: no `deform` timelines (e.g. collar wrinkle), no bezier
  easing (linear only), no IK `stretch`/`compress`, no animated IK
  `mix`/`bendPositive`. None of these were blocking for the animations
  actually used by the real film so far.
- `frame_sets` generation in Stage 02 is unchanged (still builds all 12
  baked animations) even though Stage 05 no longer uses it for any
  character that also has a Spine skeleton reference — kept deliberately
  as the fallback path described in point 2, not dead code.
- Verified visually on the real film's data after the IK fix: Pebbles Rat
  renders correctly in `grog_meets_pebbles` with the Ollama-classified
  `walk` animation, tinted to her palette, composited into the village
  background — this is now what actually ships, not a side-by-side
  comparison script.
