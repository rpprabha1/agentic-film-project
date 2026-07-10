# Stage 06 — Lighting Agent

## Purpose
Applies a color-grade/mood compositing pass (tint overlay + brightness/
contrast, optional vignette) over Stage 05's already-composited
performance frames — no physics simulation, purely compositing, per
README's tech table. Picks one of four fixed lighting presets per scene.

## Inputs
A `scene_state.json` matching the shared schema's v0.5.0+ shape (shots
with populated `performance`). In production this is Stage 05's approved
output; Stage 06's own tests use a self-contained fixture instead (Rule 3)
— tiny synthetic performance frames, no dependency on any other stage's
real output.

## Outputs
- `outputs/scene_state.json` — input scene state with each shot's
  `lighting` field populated.
- `outputs/lighting.md` — per-scene preset choice + per-shot GIF links.
- `outputs/shots/<shot_id>/lighting/{frame_0..7.png, lighting.gif}`.

## How to run standalone
From `stages/06-lighting/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Standalone test suite (fully synthetic fixtures, no live Ollama needed):
.venv\Scripts\python -m pytest -m "not integration"

# Optional: integration test against a real, running Ollama server:
ollama serve
$env:RUN_OLLAMA_INTEGRATION = "1"
.venv\Scripts\python -m pytest -m integration

# Generate real output. --performance-assets-dir defaults to --input's
# grandparent directory, which is correct here (unlike Stage 05) since
# --input IS Stage 05's own output file -- see the "Path convention" note
# in shared/scene_state_schema/README.md:
.venv\Scripts\python src/build_lighting.py --input <path-to-scene_state.json> --output-dir outputs
```

Model configurable via `OLLAMA_MODEL` (default `llama3.2:3b`), host via
`OLLAMA_HOST` — same as Stages 01-05.

## Options presented to human (Rule 7)

1. **Lighting preset vocabulary** — a fixed set of four (`bright_day`,
   `golden_hour`, `overcast`, `moody_dusk`), mirroring Stage 03's
   `PALETTES` pattern, rather than open-ended free-form color parameters
   (harder to validate/reason about with a small local model).
2. **Per-scene vs. per-shot classification** — same precedent as Stage 05:
   classified once per scene (a scene's mood is consistent throughout in
   this pipeline), output still rendered per-shot.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | Deferred approval to proceed to Stage 07 | Human said the lighting difference wasn't easy to judge from what was shown ("can't really understand the lighting") and asked to move on, with an explicit note they'll review more closely later. Not a confirmed visual sign-off — revisit if the human raises concerns on a later pass, especially the "all scenes got bright_day" limitation noted above. |

## Known limitations / follow-ups
- **All three real scenes were classified as `bright_day`** — including
  the junkyard workshop scene, where `overcast` arguably fits better. This
  isn't a code bug: manually applying `moody_dusk` and `overcast` to a
  real frame during development produced clearly distinct, correctly-toned
  results (scratch-tested, not part of committed output). The small local
  model (`llama3.2:3b`) just defaulted to the same "safe" choice on all
  three independent calls — a real quality/variety gap, same recurring
  small-model theme flagged in Stages 03-05's `ARCHITECTURE.md` entries.
  Worth a look if the human wants more visual variety across scenes.
- `moody_dusk`'s vignette is generated fresh per shot (size varies with
  each shot's crop aspect ratio) — cheap (100x100 gradient resized up) but
  not cached across shots that happen to share a size.
- `ollama_client.py` logic duplicated per stage rather than shared (Rule
  2/3); per the running `ARCHITECTURE.md` note, worth promoting to
  `shared/` once enough stages lean on the same pattern.
