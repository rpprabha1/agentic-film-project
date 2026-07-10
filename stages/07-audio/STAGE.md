# Stage 07 — Audio Agent

## Purpose
Generates a voice (via TTS) for every dialogue line, a crude amplitude-
driven lip-sync overlay for humanoid characters, and procedural whoosh SFX
for wing-flap shots. Populates `Character.voice`, the top-level `audio`
list (reserved since the baseline schema), and `Shot.lip_sync`.

## Inputs
A `scene_state.json` matching the shared schema's v0.6.0+ shape (shots
with populated `lighting`, characters with `rig`). Also needs Stage 02's
root (for rig metadata used in mouth-position math). In production this is
Stage 06's approved output; Stage 07's own tests use a self-contained
fixture (Rule 3) — synthetic rig metadata (bird + humanoid, no PNGs
needed) and tiny fixture lighting frames, no dependency on other stages'
real output. `pyttsx3`/Windows SAPI is a local OS capability, not a
cross-stage dependency, so tests call it for real rather than mocking it
(only Ollama calls are mocked).

## Outputs
- `outputs/scene_state.json` — input scene state with `Character.voice`,
  the top-level `audio` list, and each shot's `lip_sync` field populated.
- `outputs/audio.md` — character voices, per-scene dialogue/SFX links.
- `outputs/dialogue/<scene_id>/beat_<n>_<character_id>.wav`.
- `outputs/shots/<shot_id>/audio/{frame_0..7.png, audio.gif,
  sfx_whoosh.wav?}`.

## How to run standalone
From `stages/07-audio/`:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Standalone test suite (synthetic fixtures + real local pyttsx3/SAPI
# calls, no live Ollama needed):
.venv\Scripts\python -m pytest -m "not integration"

# Optional: integration test against a real, running Ollama server:
ollama serve
$env:RUN_OLLAMA_INTEGRATION = "1"
.venv\Scripts\python -m pytest -m integration

# Generate real output. --character-assets-dir is required (Stage 02
# root, for rig metadata); --lighting-assets-dir defaults to --input's
# grandparent directory, which is correct here since --input IS Stage 06's
# own output file:
.venv\Scripts\python src/build_audio.py --input <path-to-scene_state.json> --character-assets-dir <stage02-root> --output-dir outputs
```

Model configurable via `OLLAMA_MODEL` (default `llama3.2:3b`), host via
`OLLAMA_HOST` — same as Stages 01-06.

## Options presented to human (Rule 7)

1. **TTS engine** — README named ChatTTS; verified Windows SAPI via
   `pyttsx3` working on this machine first (real WAV output, two voices)
   before proposing it as the simpler alternative. Human chose: **SAPI/
   pyttsx3** over ChatTTS.
2. **Lip sync scope** — neither rig supports real lip sync (bird has no
   mouth part; humanoid has one static mouth image). Human chose: crude
   amplitude-driven mouth-indicator overlay, **humanoid only**, over
   skipping lip sync entirely.
3. **Music/SFX scope** — human chose: **procedural SFX only** (self-
   synthesized whoosh), no background music track, over spending more
   time CC0-searching for licensed music.
4. **Bird voice styling** (raised after first reviewing this stage's
   output — Bernie/Chuck sounded identical to a human character despite
   being birds) — human chose: **pitch-shift the TTS voice up** (a naive
   "chipmunk" replay-at-higher-framerate trick, `tts.pitch_shift_up`,
   factor 1.3x) over adding a separate chirp SFX or doing both. Applied
   automatically to any character with `rig.archetype == "bird"`.

## Human approval log (Rule 4)
| Date | What was approved | Notes |
|---|---|---|
| 2026-07-10 | Deferred approval to proceed to Stage 08 | Human raised the bird-voice styling gap, which was addressed (pitch-shift added). After seeing the update, human said "still not satisfied, but let's go next and see" — proceeding per explicit instruction, but this is NOT a resolved/clean sign-off. Revisit audio quality (voice styling, lip-sync crudeness, or something not yet articulated) on a later pass if the human raises it again. |

## Known limitations / follow-ups
- Bird characters get voice audio but no visual lip sync at all — their
  rig has no mouth/beak part to animate. Would need a Stage 02 rig
  extension (a separate beak part) to fix.
- The mouth-indicator overlay is a crude amplitude proxy, not phoneme-
  accurate lip sync (no actual LipKit/Rhubarb-style phoneme analysis).
  Verified visually on real output that it still lands correctly at the
  character's face and pulses with the audio — better in practice than
  the "crude" label suggests, but still just a volume-driven ellipse.
- At most one speaker's mouth is animated per shot even if a shot somehow
  covered two different speakers' dialogue beats (doesn't currently
  happen with the real shot list, but the code takes only the first
  covered cue).
- No background music score in v1 — only a wing-flap whoosh SFX.
- Bird pitch-shifting is a naive replay-faster technique (changes both
  pitch and speed together, no independent pitch control) — a real
  formant-preserving pitch shift would sound more natural but needs a
  proper DSP library, not just the `wave` module. Same 1.3x factor for
  every bird character regardless of size/personality — no per-character
  variation yet.
- `pyttsx3`/SAPI voices and exact audio timing are a per-machine OS
  capability — regenerating on a different Windows install (or a non-
  Windows OS) may sound different or fail if voices aren't installed.
- `ollama_client.py`/`camera.py` logic duplicated per stage rather than
  shared (Rule 2/3); per the running `ARCHITECTURE.md` note, worth
  promoting to `shared/` once enough stages lean on the same pattern.
