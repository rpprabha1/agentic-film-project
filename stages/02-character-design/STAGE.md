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
- `outputs/rigs/<character_id>/` — the actual rig files, tinted per
  character from a shared archetype template. Shape depends on archetype
  (see the post-review updates below):
  - bird: `{skeleton.json, texture.json, texture.png, preview.png}`
  - humanoid: `{spine_skeleton.json, spine_atlas.txt, spine_texture.png,
    <animation>/frame_0..7.png for each of 12 animations (fallback), preview.png}`
- `assets/rig_templates/{bird,humanoid,humanoid_spine}/` — the untinted
  archetype templates (built once by `build_bird_rig_template.py` /
  `build_humanoid_rig_template.py` / `build_humanoid_spine_template.py`),
  plus `assets/source/` (the original source downloads) and
  `assets/CREDITS.md`.

### Post-review update (2026-07-11)

Human requested a more dynamic/articulated character look after seeing the
v1 output. Two separate investigations followed:

- **Bird archetype**: searched extensively for a free, articulated,
  permissively-licensed bird/animal rig (OpenGameArt, itch.io, Kenney's
  Animal Pack, spinemation, DragonBones' own demo repos). Nothing free and
  bird-shaped with real bone articulation was found. Human then directed
  using DragonBones' own mecha demo rig anyway (CC BY-NC-SA,
  non-commercial, testing-phase only) as a stand-in. Implementing a
  correct hierarchical-bone renderer for it in Stage 05 hit a wall — the
  rig's base skeleton has large per-bone `skX`/`skY` values that didn't
  compose correctly under standard parent-chain 2D affine math, and
  reverse-engineering DragonBones' exact runtime semantics was judged an
  open-ended rabbit hole rather than a bounded fix. **Reverted** — the bird
  archetype is back to the original 2-part Bevouliin body+wing rig,
  unchanged from v1. See the `[2026-07-11] DragonBones mecha rig attempt
  for bird archetype: reverted` `ARCHITECTURE.md` entry. Bird archetype
  improvement is still an open follow-up (see Known limitations).
- **Humanoid archetype**: switched from the CC0 modular vector pack
  (body/head/eyes/mouth only) to the user-provided **Dark Assassin**
  animation pack — 8 frames resampled from its `idle` sequence, used as a
  pre-rendered whole-character frame sequence rather than a parts/skeleton
  rig. This is a structurally different rig shape (`rig.frame_paths`
  instead of `rig.skeleton_path`/`texture_json_path`/`texture_png_path`),
  which required a schema change (both now optional, see the shared schema
  README) and a new render path in Stage 05. See the `[2026-07-11]
  Humanoid archetype: Dark Assassin pre-rendered frames` `ARCHITECTURE.md`
  entry. License is paid/commercial-use (see `assets/CREDITS.md`) — a
  different posture than every other CC0 asset in this project, noted
  there for future audit.

### Post-review update 2 (2026-07-11): full Dark Assassin animation catalog

After reviewing the `idle`-only humanoid rig above, the human asked what
other animations the pack offers, then asked to wire in all 12 (not just
`idle`): `walk`, `run`, `attack`, `walk_attack`, `run_attack`, `jump`,
`jump_airborne`, `jump_airborne_attack`, `jump_land`, `hurt`, `die`. A new
one-time script, `src/vendor_dark_assassin_frames.py`, extracts 8
evenly-sampled frames per animation directly from
`assets/DarkAssassinAnimations.zip`; `build_humanoid_rig_template.py` now
loops over all 12 to build `assets/rig_templates/humanoid/<animation>/`.
`CharacterRig.frame_paths` (flat list, `idle` only) was replaced with
`frame_sets: dict[str, list[str]]` (keyed by animation name) — a clean
schema replace since `frame_paths` had never been reviewed/shipped. See
the `[2026-07-11] Humanoid archetype: full Dark Assassin animation
catalog` `ARCHITECTURE.md` entry for the full decision record, including
Stage 05's corresponding `AnimationType` vocabulary growth and rendering
dispatch change.

The pack also ships its actual Spine skeleton source (31-part bone rig,
not just the baked frame exports) — the human separately asked to attempt
a real Spine-format renderer using it, as a more ambitious, explicitly
experimental follow-up.

### Post-review update 3 (2026-07-11): Spine skeletal renderer adopted

The experimental Spine renderer (see Stage 05's `STAGE.md`) worked well
enough that the human chose to adopt it as the humanoid archetype's
primary rendering path, superseding the frame_sets baked-frame approach
(which stays as a fallback). This stage's part of that: new
`build_humanoid_spine_template.py` stages the raw Spine source
(`skeleton.json`/`atlas.txt`/`texture.png`, copied verbatim from
`assets/source/dark_assassin_spine/`) as a template, and
`design_characters.py` now also copies the skeleton/atlas data files
as-is and tints the atlas texture PNG per character (the same tint step
already used for the bird archetype's texture atlas), setting
`rig.spine_skeleton_path`/`spine_atlas_path`/`spine_texture_path`
alongside the existing `frame_sets`. See the `[2026-07-11] Spine skeletal
renderer adopted` `ARCHITECTURE.md` entry — including a real IK-solver bug
that a from-scratch unit test caught before this shipped.

## How to run standalone
From `stages/02-character-design/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Rebuild the rig templates from source assets (only needed if templates
# are missing or source assets change; already committed under assets/):
.venv\Scripts\python src/build_bird_rig_template.py
.venv\Scripts\python src/vendor_dark_assassin_frames.py  # one-time; re-run only if the zip changes
.venv\Scripts\python src/build_humanoid_rig_template.py
.venv\Scripts\python src/build_humanoid_spine_template.py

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
6. **Post-review, bird rig** — after "search further" (option 3 above)
   still turned up nothing free+bird-shaped+articulated, the live choices
   were: accept the flat 2-part rig as final vs. use a non-bird,
   non-commercial demo rig (DragonBones' mecha) anyway for testing. Human
   chose the mecha rig for testing. This was subsequently **reverted**
   after the rendering approach proved unworkable within reasonable
   effort (see the post-review update above and the
   `[2026-07-11] DragonBones mecha rig attempt` `ARCHITECTURE.md` entry) —
   bird archetype is back to the accepted-as-final 2-part rig, and further
   improvement remains an open question for the human to weigh in on.
7. **Post-review, humanoid rig** — human first asked to add "everything
   available" from the existing CC0 modular pack (hands/feet/hair/etc.),
   then, mid-implementation, provided a new asset (Dark Assassin pack) and
   redirected to use it for the humanoid archetype instead. Chose: Dark
   Assassin pre-rendered idle frames, superseding the CC0-modular-pack
   extension plan entirely (that pack's additional parts were never
   wired in).
8. **Post-review, humanoid animation catalog** — after seeing the `idle`
   result, asked what other animations the pack offers; presented with the
   4 most narratively-relevant options (walk/attack/hurt/run) to select
   from plus a separate yes/no on attempting the pack's real Spine
   skeleton, human chose "do all" (interpreted as: wire in the full
   12-animation catalog, not just the 4 offered) and "yes, attempt" the
   Spine skeleton. See the `[2026-07-11] Humanoid archetype: full Dark
   Assassin animation catalog` `ARCHITECTURE.md` entry.
9. **Post-review, Spine renderer scope** — before building it, the actual
   skeleton was found to need IK solving (both legs/arms) and per-vertex
   mesh skinning (all 23 parts), not simple rigid bones as originally
   pitched. Presented back as: stop here vs. attempt it anyway vs. a cheap
   rigid approximation. Human chose: **attempt it anyway**.
10. **Post-review, adopt or shelve the Spine renderer** — once it rendered
    convincingly (validated against the pack's own reference frames), the
    choice was: keep `frame_sets` only, adopt Spine as the new rendering
    path, or keep both unwired as a future option. Human chose: **adopt
    Spine as the new rendering path** (`frame_sets` kept as a fallback,
    not removed).

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | `outputs/rigs/*/preview.png` and `outputs/character_design.md` (Bernie/Chuck as bird archetype, Samantha as humanoid archetype, DragonBones rig format, CC0 asset sourcing) | Approved after reviewing preview images and a walkthrough of `texture.png`/`texture.json`. Known limitations (rough wing/body crop seam, no humanoid limbs, no palette de-dup) not flagged as blocking. |
| 2026-07-11 | *(pending)* Post-review update: bird archetype reverted to v1 (unchanged), humanoid archetype rebuilt on Dark Assassin frames (`idle` only) | Awaiting human review of the regenerated `outputs/rigs/*/preview.png` for this round before proceeding further downstream. |
| 2026-07-11 | *(pending)* Post-review update 2: humanoid rig now bakes all 12 Dark Assassin animations (`frame_sets`), confirmed rendering a non-idle (`walk`) animation on the real film's data | Awaiting human review; a real Spine skeletal renderer was attempted as a separate follow-up, since adopted (see update 3). |
| 2026-07-11 | *(pending)* Post-review update 3: humanoid rig now also carries a live Spine skeleton reference (`spine_skeleton_path`/`spine_atlas_path`/`spine_texture_path`), adopted as Stage 05's primary humanoid rendering path | Awaiting human review of the regenerated rig + Stage 05's re-rendered performance GIFs. |

## Known limitations / follow-ups
- Bird rig's `body`/`wing` split is a bounding-box crop, not a
  pixel-precise cutout — visible overlap/bleed at the seam. **Still
  unresolved** after the post-review round — the mecha-rig replacement
  attempt was reverted (see above), so this is the same limitation as v1.
  A cheaper fallback (cut legs out of the same Bevouliin source image, no
  new asset needed) was suggested but not implemented this round — open
  for the human to prioritize.
- Humanoid rig now carries **both** a live Spine skeleton reference
  (`spine_skeleton_path`/`spine_atlas_path`/`spine_texture_path` —
  Stage 05's primary rendering path) and the pre-rendered `frame_sets`
  baked frames (kept as a fallback). The Spine path can only pose what the
  actual bone/mesh rig supports — no `deform` timelines (e.g. collar
  wrinkle), no bezier easing (linear interpolation only), no IK
  stretch/compress — see the `[2026-07-11] Spine skeletal renderer
  adopted` `ARCHITECTURE.md` entry for the full list of scope cuts.
- Building a character's rig now does noticeably more work than before
  (tinting both the 96 baked frame images *and* the ~2000×750px Spine
  atlas texture) — acceptable for a one-shot per-character build step, but
  worth knowing if this stage's build time is ever a concern.
- The CC0 modular vector pack (`assets/source/cc0_modular_pack/`) is now
  unused — kept on disk in case of a future revert. Its unused
  hand/foot/hair parts were never wired in (superseded by the Dark
  Assassin pivot before that work was finished).
- Neither the bird rig nor the (now-unused) CC0 humanoid parts have
  independent limb articulation — that's a static posed rig. Not relevant
  to the new Dark Assassin humanoid (which is frame-baked, not
  parts-based).
- No cross-character palette de-duplication: each character is classified
  independently, so two characters can land on the same color (observed:
  Bernie and Samantha both got "coral" in the real sample run).
- The bird rig's skeleton/texture JSON is a hand-built minimal subset of
  real DragonBones format, not yet validated against an actual DragonBones
  runtime/player.
- `ollama_client.py` is duplicated from Stage 01 rather than shared (Rule
  2/3 — stages don't import each other's code); per the `ARCHITECTURE.md`
  entry, it should move to `shared/` once a third stage needs the same
  local-LLM pattern.
