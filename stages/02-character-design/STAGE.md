# Stage 02 — Character Design Agent

## Purpose
Turns Stage 01's characters into rigged 2D character configs: for each
character, classifies a rig archetype (bird or humanoid) and a color
palette, then produces a tinted DragonBones-style skeleton + texture atlas
+ preview image. Also finalized the project's rigging-engine choice
(DragonBones) and rig-art sourcing strategy, both left open by the baseline
architecture.

## Inputs
A `scene_state.json` matching the shared schema's v0.1.0+ `characters`
shape (path given via `--input`). In production this is Stage 01's
approved output; Stage 02's own tests use a self-contained fixture instead
(Rule 3 — no dependency on Stage 01's code or real output file).

## Outputs
- `outputs/scene_state.json` — the input scene state with each character's
  `rig` field populated (archetype, palette hex, paths to rig files).
- `outputs/character_design.md` — human-readable summary per character with
  a link to its preview image.
- `outputs/rigs/<character_id>/{skeleton.json, texture.json, texture.png,
  preview.png}` — the actual rig files, tinted per character from a shared
  archetype template.
- `assets/rig_templates/{bird,humanoid}/` — the two untinted archetype
  templates (built once by `build_bird_rig_template.py` /
  `build_humanoid_rig_template.py`), plus `assets/source/` (the original CC0
  downloads) and `assets/CREDITS.md`.

## How to run standalone
From `stages/02-character-design/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Rebuild the rig templates from source assets (only needed if templates
# are missing or source assets change; already committed under assets/):
.venv\Scripts\python src/build_bird_rig_template.py
.venv\Scripts\python src/build_humanoid_rig_template.py

# Standalone test suite (fixture-based, no live Ollama needed):
.venv\Scripts\python -m pytest -m "not integration"

# Optional: integration test against a real, running Ollama server:
ollama serve
$env:RUN_OLLAMA_INTEGRATION = "1"
.venv\Scripts\python -m pytest -m integration

# Generate real output from an actual scene_state.json:
.venv\Scripts\python src/design_characters.py --input <path-to-scene_state.json> --output-dir outputs
```

Model configurable via `OLLAMA_MODEL` (default `llama3.2:3b`), host via
`OLLAMA_HOST` (default `http://localhost:11434`) — same as Stage 01. If GPU
inference crashes with a CUDA/PTX error, force CPU mode before `ollama
serve` (see Stage 01's `STAGE.md` / the Stage 01 `ARCHITECTURE.md` entry).

## Options presented to human (Rule 7)

1. **Rigging engine** — DragonBones vs. Spine (baseline left this "TBD in
   Stage 02"). Human chose: **DragonBones** (both editor and runtime free;
   Spine's editor is paid).
2. **Rig art source**, round 1 — Claude-authors-directly-style procedural
   shapes vs. bundled official DragonBones demo assets. Human chose:
   bundled demo assets.
3. **Rig art source**, round 2 (after finding the bundled demo assets are
   CC BY-NC-SA-licensed mecha/fashion art with no bird/animal rig at all) —
   switch to procedural shapes vs. accept the mismatch vs. search further
   for a free bird rig. Human chose: search further.
4. **Rig art source**, round 3 (after finding no openly-licensed *skeletal*
   bird rig exists, only flat CC0 sprite-sheet animations) — fall back to
   procedural shapes vs. cut apart a CC0 flat sprite into parts ourselves.
   Human chose: **cut apart a CC0 sprite** — landed on two verified CC0
   sources (Bevouliin flying-bird sprite; a CC0 modular vector character
   pack), cut/cropped into a bird archetype and a humanoid archetype. See
   the two `[2026-07-10]` `ARCHITECTURE.md` entries for the full trail.
5. **Archetype/palette classification method** — deterministic keyword
   rules vs. calling the local Ollama model (consistent with Stage 01).
   Chose: Ollama, same backend/pattern as Stage 01's generation.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | `outputs/rigs/*/preview.png` and `outputs/character_design.md` (Bernie/Chuck as bird archetype, Samantha as humanoid archetype, DragonBones rig format, CC0 asset sourcing) | Approved after reviewing preview images and a walkthrough of `texture.png`/`texture.json`. Known limitations (rough wing/body crop seam, no humanoid limbs, no palette de-dup) not flagged as blocking. |

## Known limitations / follow-ups
- Bird rig's `body`/`wing` split is a bounding-box crop, not a
  pixel-precise cutout — visible overlap/bleed at the seam.
- Humanoid rig has no arms/legs/hair in v1 (body/head/eyes/mouth only) —
  reads as "a floating head on a small stub," not a full body. The source
  pack has hair/hand/foot parts available if a future pass wants to add
  them.
- Neither rig has independent limb articulation (e.g. a separate
  arm/elbow bone) — that's a static posed rig. Stage 05 (Animation) can
  extend the skeleton if/when it needs more articulation; not built ahead
  per Rule 1.
- No cross-character palette de-duplication: each character is classified
  independently, so two characters can land on the same color (observed:
  Bernie and Samantha both got "coral" in the real sample run).
- The skeleton/texture JSON is a hand-built minimal subset of real
  DragonBones format, not yet validated against an actual DragonBones
  runtime/player.
- `ollama_client.py` is duplicated from Stage 01 rather than shared (Rule
  2/3 — stages don't import each other's code); per the `ARCHITECTURE.md`
  entry, it should move to `shared/` once a third stage needs the same
  local-LLM pattern.
