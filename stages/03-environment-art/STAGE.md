# Stage 03 — Environment/Art Agent

## Purpose
Builds layered ("multiplane") background art and staging for Stage 01's
locations: for each location, classifies a background archetype (village
or junkyard), whether it's festive, and a color palette, then procedurally
draws four depth layers (sky/far/mid/ground) that a later multiplane camera
(Stage 04) can pan/zoom across.

## Inputs
A `scene_state.json` matching the shared schema's v0.1.0+ `locations` shape
(path via `--input`). In production this is Stage 02's approved output;
Stage 03's own tests use a self-contained fixture instead (Rule 3).

## Outputs
- `outputs/scene_state.json` — input scene state with each location's
  `environment` field populated.
- `outputs/environment_design.md` — human-readable summary per location
  with a preview link.
- `outputs/environments/<location_id>/{sky,far,mid,ground}.png,
  layers.json, preview.png` — the actual depth-layer files.

## How to run standalone
From `stages/03-environment-art/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Standalone test suite (no live Ollama needed):
.venv\Scripts\python -m pytest -m "not integration"

# Optional: integration test against a real, running Ollama server:
ollama serve
$env:RUN_OLLAMA_INTEGRATION = "1"
.venv\Scripts\python -m pytest -m integration

# Generate real output from an actual scene_state.json:
.venv\Scripts\python src/build_environments.py --input <path-to-scene_state.json> --output-dir outputs
```

Model configurable via `OLLAMA_MODEL` (default `llama3.2:3b`), host via
`OLLAMA_HOST` — same as Stages 01-02.

## Options presented to human (Rule 7)

1. **Background art source** — tried a found CraftPix free cartoon
   parallax pack first; its download turned out to be a JS/account-gated
   page (not fetchable), and its actual themes couldn't be confirmed.
   Human chose to switch to **procedural Pillow-drawn layers** rather than
   keep asset-hunting (matches the reasoning that almost won for character
   art in Stage 02). See the `[2026-07-10] Environment art` entry in
   `ARCHITECTURE.md`.
2. **Archetype/palette classification method** — deterministic keyword
   rules vs. calling the local Ollama model. Chose: Ollama, consistent
   with Stages 01-02.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | `outputs/environments/*/preview.png` and `outputs/environment_design.md` (village/festive Sky Festival Square, junkyard/non-festive Junkyard, procedural Pillow-drawn layers) | Approved ("nice job.. proceed to next"). Known limitations (4-layer scope, one-off model misclassification during generation, fixed-seed shape layouts) not flagged as blocking. |

## Known limitations / follow-ups
- v1 has only 4 depth layers (sky/far/mid/ground), no extra foreground
  set-dressing props (lamppost, market stall, barrel, etc.) — easy to add
  later as more `layers` entries, no schema change needed.
- The small local model (`llama3.2:3b`) misclassified "Junkyard" as the
  `village` archetype on one real generation run (description clearly says
  "a scrap heap" — should have been unambiguous). Confirmed via repeated
  calls that `junkyard` is the far more common answer; treated as sampling
  noise and regenerated. Worth watching if this recurs across more
  locations — may need a stronger model or firmer prompt wording.
- Layer `depth` values are a placeholder parallax-speed hint not yet
  consumed by any stage — Stage 04 (Cinematography) will need to actually
  use them for camera pan/zoom.
- Silhouette shapes (hills, rooftops, scrap piles, fences) use a fixed
  random seed per shape type, so all village locations currently produce
  visually identical building/hill layouts (only color palette and
  festive/non-festive differ) — fine for one location each right now, would
  need per-location seeding if the story ever has multiple villages/
  junkyards that should look distinct.
- `ollama_client.py` is duplicated per stage rather than shared (Rule 2/3);
  per the running `ARCHITECTURE.md` note, this should move to `shared/`
  once enough stages use the same local-LLM pattern.
