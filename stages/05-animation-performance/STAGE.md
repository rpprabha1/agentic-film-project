# Stage 05 — Animation/Performance Agent

## Purpose
Poses Stage 02's character rigs within Stage 03's backgrounds, at ground
positions consistent with Stage 04's shot framing, and renders a short
looping animation (8 frames + GIF) per shot showing each scene's characters
performing a simple animation (idle bob/wing flap for birds; a real posed
bone animation for humanoids). Since the 2026-07-11 post-review updates,
this stage supports three rig rendering paths from Stage 02: parts-based
DragonBones-style skeleton/atlas rigs (bird archetype, posed here in
Python/Pillow), a live Spine bone-skeleton renderer (`spine_rig.py` —
humanoid archetype's primary path, forward-kinematics + IK + per-vertex
mesh skinning), and pre-rendered whole-character frame-sequence rigs
(humanoid fallback if no Spine skeleton is present on the rig).

## Inputs
A `scene_state.json` matching the shared schema's v0.4.0+ shape (characters
with `rig`, locations with `environment`, populated `shots`). In production
this is Stage 04's approved output; Stage 05's own tests use fully
synthetic fixtures instead (Rule 3) — tiny hand-built rigs and a solid-color
background, no dependency on any other stage's real output.

## Outputs
- `outputs/scene_state.json` — input scene state with each shot's
  `performance` field populated.
- `outputs/performance.md` — per-scene animation choices + per-shot GIF
  links.
- `outputs/shots/<shot_id>/performance/{frame_0..7.png, performance.gif}`.

## How to run standalone
From `stages/05-animation-performance/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Standalone test suite (fully synthetic fixtures, no live Ollama needed):
.venv\Scripts\python -m pytest -m "not integration"

# Optional: integration test against a real, running Ollama server:
ollama serve
$env:RUN_OLLAMA_INTEGRATION = "1"
.venv\Scripts\python -m pytest -m integration

# Generate real output. Needs THREE directories (see "Path convention" in
# shared/scene_state_schema/README.md) since this stage is the first to
# combine assets from three different upstream stages in one render:
.venv\Scripts\python src/build_performance.py --input <path-to-scene_state.json> --character-assets-dir <stage02-root> --environment-assets-dir <stage03-root> --output-dir outputs
```

Model configurable via `OLLAMA_MODEL` (default `llama3.2:3b`), host via
`OLLAMA_HOST` — same as Stages 01-04.

## Options presented to human (Rule 7)

1. **Animation vocabulary scope** — given Stage 02's rigs only articulate
   a bird's wing (no arm/leg bones on either archetype), the realistic
   options were: (a) limit to `idle`/`flap_wings` now, or (b) extend the
   humanoid rig with arm bones first to support gestures (wave, point).
   Chose (a) — matches Stage 02's own "extend if/when needed" note, keeps
   this stage's scope to what the existing rigs actually support.
2. **Per-scene vs. per-shot animation classification** — README says "per
   shot," but the rig fidelity doesn't support meaningfully different
   per-shot variation yet. Classified once per character per scene
   instead; the *rendered* output is still per-shot. Flagged in the plan,
   not decided silently — logged in `ARCHITECTURE.md`.
3. **Multi-base-dir CLI** — following Stage 04's explicit `--base-dir`
   precedent rather than fragile path auto-detection, added
   `--character-assets-dir` and `--environment-assets-dir`. Now three
   base-dir concerns feed this one stage; flagged in `ARCHITECTURE.md` and
   the shared schema README as worth a real fix (e.g. absolute-path
   normalization) if a future stage needs a fourth.
4. **Post-review: rendering a frame-sequence rig (2026-07-11)** — Stage
   02's humanoid archetype switched to Dark Assassin pre-rendered frames
   (see its `STAGE.md`), which this stage has no bone/parts data for at
   all. Options were: (a) dispatch on `rig.frame_paths` being set and add a
   dedicated whole-frame paste path alongside the existing parts-based
   poser, or (b) force every rig through one unified code path. Chose (a)
   — the two rig shapes are different enough (baked frames vs. live
   posing) that a shared abstraction would be forced; a `functools.partial`
   dispatch per character keeps both paths simple. A separate, more
   ambitious attempt to build a real hierarchical bone-transform compositor
   (for a DragonBones mecha rig the human directed as a bird-archetype
   test) was implemented (`hierarchical_rig.py`) but produced visibly
   broken output and was reverted/deleted once that asset attempt itself
   was reverted — see the `[2026-07-11] DragonBones mecha rig attempt`
   `ARCHITECTURE.md` entry.
5. **Post-review: full animation catalog (2026-07-11)** — once Stage 02
   started baking all 12 Dark Assassin animations (`rig.frame_sets`), this
   stage needed to actually *use* the classified `animation` value for
   frame-sequence rigs instead of always playing `idle` back (a gap that
   existed since the frame-sequence path was first added — noted then,
   closed now). `VALID_ANIMATIONS` grew to all 13 values (12 humanoid +
   `flap_wings`), with gating flipped from "only `flap_wings` needs a
   check" to an explicit bird-only/humanoid-only split, and the
   classification prompt (`prompts.py`) now gives the LLM real guidance on
   when each animation fits rather than just listing names.
6. **Post-review: attempt a real Spine renderer? (2026-07-11)** — before
   writing any code, the actual skeleton was found to need IK solving
   (both legs/arms) and per-vertex mesh skinning (all 23 parts), harder
   than the simple bone-hierarchy renderer originally pitched. Presented
   back as: stop vs. attempt anyway vs. a cheap rigid approximation. Human
   chose: attempt it anyway.
7. **Post-review: adopt or shelve the Spine renderer? (2026-07-11)** —
   once `spine_rig.py` rendered convincingly (validated against the pack's
   own reference frames for `idle`/`walk`/`Attack`), the choice was: keep
   `frame_sets` only, adopt live Spine posing as the new default, or keep
   both with Spine unwired. Human chose: **adopt Spine as the new
   rendering path** — `render_scene_frames` now checks
   `rig.spine_skeleton_path` first, falling back to `rig.frame_sets` only
   if unset. Writing real unit tests for this (Rule 3) immediately caught
   a genuine bug in the two-bone IK solver's bent-target case (wrong sign
   convention for the second bone's angle) that the earlier by-eye
   validation had missed — see the `[2026-07-11] Spine skeletal renderer
   adopted` `ARCHITECTURE.md` entry for the fix.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | `outputs/shots/*/performance/performance.gif` and `outputs/performance.md` (idle bob for dialogue scenes, wing-flap for the flight scene) | Approved "good for initial stage." Known limitations (wing-seam artifact, placeholder-blocking edge clipping, multi-base-dir friction) not flagged as blocking. |
| 2026-07-11 | *(pending)* Post-review update: frame-sequence rig rendering path added for the new Dark Assassin humanoid rig; bird archetype rendering unchanged | Awaiting human review alongside Stage 02's regenerated rig previews. |
| 2026-07-11 | *(pending)* Post-review update 2: all 12 baked animations now selectable and actually rendered (not just `idle`); confirmed on real data — Ollama classified Pebbles Rat as `walk` in `grog_meets_pebbles`, rendered pose visibly differs from idle | Awaiting human review; superseded as the primary path by the Spine renderer below (kept as its fallback). |
| 2026-07-11 | *(pending)* Spine skeletal renderer adopted as the humanoid archetype's primary rendering path; real unit tests added and an IK-solver bug fixed before shipping; verified on the real film (Pebbles Rat, `walk`, `grog_meets_pebbles`), ~38s total Stage 05 runtime | Awaiting human review of the regenerated `outputs/shots/*/performance/performance.gif`. See `ARCHITECTURE.md` for known scope cuts (no `deform`/bezier/IK-stretch). |

## Known limitations / follow-ups
- The Spine renderer (humanoid archetype's primary path) has real scope
  cuts vs. a full Spine runtime: no `deform` timelines (e.g. a collar
  wrinkle animation), no bezier easing (linear interpolation only), no IK
  `stretch`/`compress`, no animated IK `mix`/`bendPositive` (only static
  setup values). None of these were blocking for the animations actually
  used by the real film so far — see `ARCHITECTURE.md` for the full list
  and why each was judged safe to cut.
- `frame_sets` (baked frames) remains as the fallback path for any
  humanoid rig without a Spine skeleton reference — it has the same "no
  true posing, exact baked loop only" limitation as before, but is no
  longer the primary path for any rig produced by the current Stage 02.
- Per-triangle PIL affine texture warping (23 meshes × several hundred
  triangles per frame) is the likely cost driver behind Stage 05's ~38s
  real-data runtime — acceptable for a batch pipeline, but would need
  optimization (e.g. numpy-vectorized rasterization) if this stage's
  runtime ever becomes a bottleneck.
- `stages/07-audio/src/build_audio.py`'s SFX trigger only checks for
  `"flap_wings"` — none of the 11 new humanoid animations trigger any SFX
  yet. Out of scope for this stage's own revision; flagged for Stage 07's
  own feedback round (`attack`/`hurt`/`die` are the obvious candidates).
- Wing-flap rotation is approximated around the wing image's own center
  (Stage 02 rigs don't carry a joint pivot) — produces a small visible
  seam/gap at the wing-body join mid-flap. Cosmetic; would need Stage 02's
  rig format to carry real pivot points to fix properly.
- Character ground position still uses Stage 04's placeholder blocking
  scheme (evenly spaced marks) — a character can appear partially clipped
  at a shot's frame edge if their mark falls just outside a tight
  medium/close-up crop (observed: Chuck partially visible at the edge of a
  medium shot framed on Samantha). Not a bug, just a placeholder-blocking
  artifact — will improve once real staging/blocking exists.
- Idle bob (±4px) is subtle at this resolution — intentional (avoids
  looking jittery) but easy to miss at a glance; worth a look if a human
  reviewer expects more visible "aliveness."
- `characters_in_scene` (own copy of Stage 04's logic) only picks up
  characters with dialogue lines — same limitation Stage 04 already
  documented, still unresolved (would need a schema change to let action
  beats reference character IDs).
- `ollama_client.py`/`camera.py` logic duplicated per stage rather than
  shared (Rule 2/3); per the running `ARCHITECTURE.md` note, worth
  promoting to `shared/` once enough stages lean on the same patterns.
