# Stage 01 — Script & Story Agent

## Purpose
Turns a one-line human-supplied premise (the "idea") into a structured scene
outline with characters, locations, scenes, and dialogue/action beats,
matching the shared scene-state schema. This is the first stage in the
pipeline and owns finalizing that schema (v0.1.0).

## Inputs
A logline/premise string, supplied by the human (see "Options presented to
human" below — the human picks or provides this before generation runs).
No upstream stage data is required (this is the first stage).

## Outputs
- `outputs/scene_state.json` — schema-valid scene state (project,
  characters, locations, scenes with beats; `shots` and `audio` left as
  empty arrays for later stages).
- `outputs/script.md` — human-readable screenplay rendering of the same
  data, for easy review.

## How to run standalone
From `stages/01-script-story/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Standalone test suite (no external dependencies, no live Ollama needed):
.venv\Scripts\python -m pytest -m "not integration"

# Optional: integration test against a real, running Ollama server:
ollama serve   # in another terminal, if not already running
$env:RUN_OLLAMA_INTEGRATION = "1"
.venv\Scripts\python -m pytest -m integration

# Generate real output (requires Ollama running + the model pulled):
ollama pull llama3.2:3b
.venv\Scripts\python src/generate_story.py --logline "<your premise>" --output-dir outputs
```

Model is configurable via `OLLAMA_MODEL` env var (default `llama3.2:3b`);
Ollama host via `OLLAMA_HOST` (default `http://localhost:11434`).

**Note on this machine:** GPU inference crashed with a CUDA/PTX toolchain
error. Worked around by forcing CPU-only inference before starting the
server:
```
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:OLLAMA_LLM_LIBRARY = "cpu"
ollama serve
```
See the `[2026-07-10] Generation backend for Stage 01` entry in
`ARCHITECTURE.md` for details.

## Options presented to human (Rule 7)

1. **Generation backend** — Claude authors content directly vs. code calling
   a local Ollama model vs. code calling a hosted LLM API. Human chose:
   local Ollama, starting with a basic/small model, upgradeable later.
   Logged in `ARCHITECTURE.md`.
2. **Language/runtime** — Python vs. TypeScript/Node for this stage's code.
   Human chose: Python.
3. **Story premise** — three draft loglines offered (*The Last Umbrella*,
   *Borrowed Wings*, *The Quiet Between*), each with a different
   character count/tone. Human chose: **Borrowed Wings** (a flightless bird
   builds a glider to prove itself before the Sky Festival).
4. **Ollama model** — defaulted to `llama3.2:3b` (~2GB, small/basic per the
   human's request), overridable via `OLLAMA_MODEL` env var rather than
   hard-coded, so upgrading later is a config change.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | `outputs/scene_state.json` and `outputs/script.md` (premise: "Borrowed Wings", generated via local Ollama `llama3.2:3b`) | Approved as an initial/first-pass output ("Looks okay for initial change"). Scene-ordering quirk noted under Known limitations was not flagged as blocking. |

## Known limitations / follow-ups
- The generated sample (`llama3.2:3b`) tells its 3 scenes slightly out of
  chronological order (the festival "I've built it!" scene appears before
  the workshop-building scene, then the flight scene) — schema-valid but a
  content/ordering quirk worth a look before treating this as a template
  for future generations. Likely improves with a stronger model or a
  tightened prompt (explicit "scenes must be in story order" instruction).
- Retry-on-failure logic (`generate_scene_state`, up to 3 attempts) has only
  been exercised against mocked failures in tests, not a live model that
  actually produces malformed JSON — worth watching in practice.
- `ollama_client.py` is stage-local for now; per the Rule 5 entry in
  `ARCHITECTURE.md`, it should move to `shared/` once a second stage needs
  local-LLM generation, to avoid duplication.
- No retry/backoff for transient Ollama connection errors beyond the
  existing JSON-validation retry loop (they share the same retry budget).
