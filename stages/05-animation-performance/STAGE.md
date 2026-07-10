# Stage 05 — Animation/Performance Agent

## Purpose
Poses Stage 02's DragonBones-style character rigs within Stage 03's
backgrounds, at ground positions consistent with Stage 04's shot framing,
and renders a short looping animation (8 frames + GIF) per shot showing
each scene's characters performing a simple animation (idle bob, or wing
flap for birds).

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

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | `outputs/shots/*/performance/performance.gif` and `outputs/performance.md` (idle bob for dialogue scenes, wing-flap for the flight scene) | Approved "good for initial stage." Known limitations (wing-seam artifact, placeholder-blocking edge clipping, multi-base-dir friction) not flagged as blocking. |

## Known limitations / follow-ups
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
