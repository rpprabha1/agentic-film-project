# Stage 04 — Cinematography Agent

## Purpose
Breaks each scene into a shot list: for every scene, decides a sequence of
camera setups (wide/medium/close-up) covering all of its beats in order,
computes the camera framing rectangle for each shot, and renders a
reviewable preview (background + framing box) and crop ("what the camera
sees") per shot. Populates the top-level `shots` array left empty since
Stage 01.

## Inputs
A `scene_state.json` matching the shared schema's v0.3.0+ shape (locations
with `environment`, scenes with beats). In production this is Stage 03's
approved output; Stage 04's own tests use a self-contained fixture instead
(Rule 3), including a tiny fixture background PNG.

## Outputs
- `outputs/scene_state.json` — input scene state with the top-level
  `shots` list populated.
- `outputs/shot_list.md` — human-readable shot list per scene with
  preview/crop links.
- `outputs/shots/<shot_id>/{preview.png, crop.png}` — preview.png is the
  full location background with a red rectangle showing the camera framing;
  crop.png is that region cropped and scaled up.

## How to run standalone
From `stages/04-cinematography/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Standalone test suite (no live Ollama needed):
.venv\Scripts\python -m pytest -m "not integration"

# Optional: integration test against a real, running Ollama server:
ollama serve
$env:RUN_OLLAMA_INTEGRATION = "1"
.venv\Scripts\python -m pytest -m integration

# Generate real output from an actual scene_state.json. --base-dir must
# point at the STAGE ROOT that produced --input (paths embedded in
# scene_state.json, e.g. environment.preview_path, are relative to that
# stage's own root, not to this stage's cwd -- see the "Path convention"
# note in shared/scene_state_schema/README.md):
.venv\Scripts\python src/build_shot_list.py --input <path-to-scene_state.json> --base-dir <that-stage's-root> --output-dir outputs
```

Model configurable via `OLLAMA_MODEL` (default `llama3.2:3b`), host via
`OLLAMA_HOST` — same as Stages 01-03.

## Options presented to human (Rule 7)

1. **Stage 03/04 "staging" scope split** — README describes Stage 03 as
   also covering "staging layout," but the already-approved Stage 03 only
   built background art (no character positions). Rather than reopening
   Stage 03 (which would need re-approval), Stage 04 was scoped to own a
   minimal placeholder blocking scheme (characters evenly spaced along the
   ground line, purely to compute camera-rect centers) as part of its own
   camera-framing logic. Flagged in the plan rather than decided silently;
   logged in `ARCHITECTURE.md`.
2. **Shot-breakdown method** — deterministic rules (e.g. always one wide +
   one medium per dialogue exchange) vs. calling the local Ollama model.
   Chose: Ollama, consistent with Stages 01-03.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | `outputs/shots/*/{preview.png,crop.png}` and `outputs/shot_list.md` (3-scene shot breakdown, placeholder-blocking camera framing) | Approved "okay for a start" — known limitations (placeholder blocking, crude duration heuristic, action-only characters not eligible as focus) not flagged as blocking. |

## Known limitations / follow-ups
- `camera_rect` centers on a **placeholder** blocking scheme (evenly
  spaced marks along the ground line), not real character positions —
  once real staging/blocking exists (Stage 05 or a future amendment), this
  math should be revisited.
- Discovered and fixed a real bug during this stage's build: paths
  embedded in `scene_state.json` (e.g. `environment.preview_path`) are
  relative to the *producing* stage's root, not to whatever directory a
  later stage runs from — this wasn't documented anywhere before. Fixed
  via an explicit `--base-dir` CLI option and documented in
  `shared/scene_state_schema/README.md`'s new "Path convention" section.
  Every earlier stage's `ollama_client.py`/output-writing pattern already
  implicitly followed this convention; it just hadn't been written down.
- The small local model (`llama3.2:3b`) needed real prompt hardening
  (explicit "never reuse a beat index," a worked example, an explicit
  anti-numeric-ID warning after it twice emitted `focus_character_id: 1`
  instead of a character-id string) and a higher retry budget (8 attempts,
  up from 3) to reliably produce valid shot breakdowns. This is a
  recurring pattern across Stages 03-04 with this small model — worth
  reconsidering a stronger model if later stages hit the same wall harder
  (see `ARCHITECTURE.md`'s Ollama backend entry, which already flagged
  this as a possibility).
- `characters_in_scene` only picks up characters who speak (dialogue
  beats); a character who only appears in action-beat descriptions (e.g.
  Bernie in Scene 2, who is mentioned in action text but has no dialogue
  line there) won't get a placeholder mark or be eligible as a shot's
  focus character. Fine for now since action beats don't reference
  character IDs in the schema; would need a schema change to fix properly.
- `duration_hint_seconds` is a crude `max(1.5, beats_covered * 2.0)`
  heuristic, not informed by actual dialogue length or performance timing.
- `ollama_client.py` is duplicated per stage rather than shared (Rule 2/3);
  per the running `ARCHITECTURE.md` note, this should move to `shared/`
  once enough stages use the same local-LLM pattern.
