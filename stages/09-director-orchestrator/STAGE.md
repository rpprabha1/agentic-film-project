# Stage 09 — Director/Orchestrator Agent

## Purpose
Coordinates Stages 01-08 end to end: runs each stage's own CLI (in its own
venv) with the correct arguments in sequence, stopping and reporting
clearly on the first failure. After a full run succeeds, asks Ollama for
a short director's summary of the finished film. Built last on purpose
(Rule 1) — it coordinates real stages, which had to exist first.

## Inputs
No `scene_state.json` input of its own for the orchestration step — it
drives Stages 01-08's own CLIs, each reading the previous stage's output
exactly as a human operator would. The director's-summary step reads
Stage 08's final `scene_state.json` (matching the shared schema's v0.8.0
shape). Tests use a self-contained fixture instead (Rule 3) — a static
`scene_state.json`, plus mocked `subprocess.run`/Ollama calls (no real
stage script execution or model calls in the standalone suite).

## Outputs
- `outputs/pipeline_report.md` — which stages ran, pass/fail, timing.
- `outputs/director_summary.md` — the closing summary (only written if
  every stage in the requested range succeeded).

## How to run standalone
From `stages/09-director-orchestrator/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Standalone test suite (mocked subprocess + mocked Ollama, no real stage
# scripts or model calls):
.venv\Scripts\python -m pytest -m "not integration"

# Optional: integration test against a real, running Ollama server:
ollama serve
$env:RUN_OLLAMA_INTEGRATION = "1"
.venv\Scripts\python -m pytest -m integration

# Run the REAL, full pipeline (regenerates every upstream stage's
# outputs from scratch -- see Known limitations before doing this):
$env:FFMPEG_BIN = "<path to ffmpeg.exe>"   # if not yet on PATH
.venv\Scripts\python src/run_pipeline.py --logline "<a story premise>" --output-dir outputs

# Or run/resume a sub-range (e.g. only Stages 4-6):
.venv\Scripts\python src/run_pipeline.py --from-stage 4 --to-stage 6 --output-dir outputs
```

## Options presented to human (Rule 7)

1. **"Makes final calls when other agents disagree"** — this pipeline is
   strictly sequential with no competing proposals to arbitrate, so this
   stage implements no conflict-resolution mechanism. An explicit scope
   match to what was actually built, not a missed feature — logged in
   `ARCHITECTURE.md` rather than silently building nothing and hoping it
   wasn't noticed.
2. **Full real end-to-end verification** — before running the real
   8-stage regeneration (the only true way to validate an orchestrator),
   backed up all 8 stages' existing approved outputs to a timestamped
   folder outside any stage directory, since Rule 6 (no commits) means
   there's no git safety net if a full regenerate overwrites content a
   human wanted to keep. This wasn't a formal Rule 7 "options to the
   human" moment so much as a judgment call flagged transparently before
   acting — noting it here for the record.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| | | *(pending — awaiting human review of `outputs/director_summary.md` and the regenerated `stages/08-editing/outputs/final_cut.mp4`, "The Skybound Outcast")* |

## Known limitations / follow-ups
- **Running the full pipeline regenerates every upstream stage's outputs
  from scratch.** There is no versioning/rollback beyond manual backups
  (Rule 6 forbids commits) — the "Flight of a Dream" content approved
  across Stages 01-08 earlier in this project was backed up to
  `_pre_stage09_backup_<timestamp>/` before this stage's real verification
  run replaced it with a fresh generation, "The Skybound Outcast," to
  prove the orchestrator actually works end-to-end.
- **Found and fixed a real bug during that verification**: Stage 01's
  full story-generation prompt takes ~130s on this machine's CPU-only
  Ollama inference — just over the previous 120s client timeout, causing
  consistent (not flaky) failures. Fixed by bumping the default timeout
  to 300s in every stage's own `ollama_client.py` copy. This is still a
  machine-tuned constant, not derived from any real measurement guarantee
  — a slower machine could still hit it; a faster one (or GPU inference)
  wouldn't need it this high.
- No partial-failure resume beyond `--from-stage`/`--to-stage` — if Stage
  05 fails, rerunning `--from-stage 5` works, but there's no automatic
  detection of "which stage last succeeded."
- The director's summary is free-form prose (no structured validation) —
  unlike every other stage's Ollama call, there's no JSON schema to
  retry against; only transient `OllamaError`s trigger a retry.
- `pipeline.py`'s stage-argument wiring is hardcoded to this specific
  repo's folder layout (`stages/NN-name/`) — reasonable for this project,
  not a general-purpose pipeline framework.
