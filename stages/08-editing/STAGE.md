# Stage 08 — Editing Agent

## Purpose
Assembles every shot's final lip-synced frames + audio (dialogue, SFX, or
silence) into a per-shot MP4 clip, then concatenates all clips in story
order into one `final_cut.mp4`. Populates the top-level `final_cut` field.

## Inputs
A `scene_state.json` matching the shared schema's v0.7.0+ shape (shots
with populated `lip_sync`, populated top-level `audio`). In production
this is Stage 07's approved output; Stage 08's own tests use a
self-contained fixture (Rule 3) — a tiny real GIF + tiny real WAV files
(sine tones via ffmpeg's `lavfi` source), no dependency on other stages'
real output. `ffmpeg` is a local OS-level tool, not a cross-stage
dependency, so tests call it for real (no mocking needed at all in this
stage — no Ollama is used here either, see below).

## Outputs
- `outputs/scene_state.json` — input scene state with the top-level
  `final_cut` field populated.
- `outputs/editing.md` — shot list in story order + links.
- `outputs/shots/<shot_id>/clip.mp4` — one MP4 per shot.
- `outputs/final_cut.mp4` — the assembled film.

## How to run standalone
From `stages/08-editing/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Standalone test suite (real ffmpeg calls on tiny fixtures):
.venv\Scripts\python -m pytest

# Generate real output. --assets-dir defaults to --input's grandparent
# directory, which is correct here since --input IS Stage 07's own output
# file (see the "Path convention" note in shared/scene_state_schema/README.md):
.venv\Scripts\python src/build_final_cut.py --input <path-to-scene_state.json> --output-dir outputs
```

No `OLLAMA_MODEL`/`OLLAMA_HOST` env vars — this stage doesn't call Ollama
(see Options below). If `ffmpeg` isn't on PATH yet after installing it
(shell not restarted), set `FFMPEG_BIN` to its full path first.

## Options presented to human (Rule 7)

1. **Video assembly tool** — README named Remotion; human chose **ffmpeg
   directly** after confirming neither was installed and that this
   stage's actual job (stitch existing GIFs + WAV audio, hard cuts only)
   doesn't need Remotion's React-based compositing power.
2. **No Ollama in this stage** — not a missed option, an explicit Rule 7
   "genuinely one correct way" call: assembling exactly the shots Stage 04
   already ordered, as hard cuts, needs no creative decision at this
   stage's current scope.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | Deferred approval to proceed to Stage 09 | Human said "there are issues, but okay for initial stage.. next proceed next" — proceeding per explicit instruction. Not a clean sign-off; specific issues weren't articulated. Revisit if raised again (likely candidates: hard cuts feeling abrupt, letterboxing, overall pacing/duration). |

## Known limitations / follow-ups
- `editing.md`'s per-shot links show Stage 04's `crop_path` values
  unresolved (relative to Stage 04's root, not Stage 08's) — cosmetic,
  the links won't open directly from here. `final_cut.mp4` itself is
  correct and doesn't depend on this. Not fixed now (would need yet
  another asset-base-dir just for markdown display).
- Hard cuts only — no crossfades/transitions between shots.
- Canvas is a fixed `640x480` letterboxed frame; higher resolution or a
  different aspect ratio would need revisiting `ffmpeg_utils.CANVAS_SIZE`.
- `FFMPEG_BIN`/PATH resolution is per-machine, same category of limitation
  as Stage 07's `pyttsx3`/SAPI dependency on this specific Windows install.
- Each shot's audio duration (not `duration_hint_seconds`) now drives that
  shot's actual clip length when dialogue/SFX exists — a real
  improvement over Stage 04's original crude heuristic, but only takes
  effect here in Stage 08's final assembly, not reflected back into
  earlier stages' own outputs.
