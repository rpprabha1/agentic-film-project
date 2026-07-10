# Asset Credits

## Bird archetype source

**Bevouliin Free Flying Bird Game Character Sprite Sheets**
https://opengameart.org/content/bevouliin-free-flying-bird-game-character-sprite-sheets
License: CC0 — no attribution legally required, safe for any use including commercial.
Used: `fly/frame-1.png`, cropped into `body` and `wing` parts for the bird
rig template (`assets/rig_templates/bird/`). Credited anyway as good practice.

*(An attempt was made to replace this with DragonBones' own mecha demo rig
for more articulation — reverted; see the `[2026-07-10] DragonBones mecha
rig attempt for bird archetype: reverted` entry in `ARCHITECTURE.md`. The
CC0 modular vector pack below is still on disk under
`assets/source/cc0_modular_pack/` from that same round of exploration —
currently unused now that the humanoid archetype uses Dark Assassin
instead, kept in case of a future revert.)*

## Humanoid archetype source

**Dark Assassin Animation Pack** by BOJEDIMA
Contact: panchenkorare@gmail.com
License: **Paid, commercial-use license** (see `assets/DarkAssassinAnimations.zip`
→ `DarkAssassinAnimations/LICENSE.txt` for the full text). Summary: personal
AND commercial use permitted, modification permitted, redistribution/resale
of the assets themselves prohibited, attribution appreciated but not
required. This is a fundamentally different license posture than every
other asset in this project (which are all CC0) — it's fine to use here
(the license explicitly allows it) but note it if this project's asset
licensing is ever audited collectively.

Used two ways:
1. **Baked frames (fallback path)**: 8 frames evenly resampled from each of
   the pack's 12 `Frames/<animation>/` sequences (e.g.
   `character for spine-idle_00.png` through `_80.png` for `idle`),
   uniformly cropped to their shared union bounding box (not each frame's
   own bbox, to avoid frame-to-frame jitter), for the humanoid rig
   template (`assets/rig_templates/humanoid/`).
2. **Live Spine skeleton (primary rendering path)**: the pack's actual
   Spine source — `Animation/DarkAssassin.{json,atlas,png}` (a real
   38-bone skeleton with IK constraints and 23 per-vertex weighted mesh
   attachments) — vendored to
   `assets/source/dark_assassin_spine/` and staged as a template
   (`assets/rig_templates/humanoid_spine/`) for Stage 05's `spine_rig.py`
   to pose live. This replaced the baked-frames approach as the primary
   path (baked frames remain as a fallback) — see the
   `[2026-07-11] Spine skeletal renderer adopted` entry in
   `ARCHITECTURE.md`. Note: `Animation/images/*.png` (the 31 individual
   unpacked part images) were also vendored alongside the atlas but are
   unused by the renderer (it reads directly from the packed
   `DarkAssassin.png` atlas + `.atlas` region data) — kept only as
   reference material from development.

This replaced the CC0 modular vector pack (still referenced above) after
human feedback that the humanoid archetype needed to look more dynamic —
see the `[2026-07-10] Humanoid archetype: Dark Assassin pre-rendered
frames` entry in `ARCHITECTURE.md`.
