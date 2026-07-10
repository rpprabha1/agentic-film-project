# 2D Agentic Film Studio — Project Overview

## What this is

An end-to-end, code-driven, multi-agent pipeline for producing short 2D animated
films — deliberately **not** using AI-generated video frames. Every visual output
is produced by deterministic tools (rigged 2D puppets, procedural layout, real
render engines) that are *orchestrated* by LLM agents, each playing one film-crew
role. The aesthetic goal is handmade/stylized, not photoreal or AI-video-sloppy.

## Why this architecture

Researched and validated against prior art before starting:

- **FilmAgent** (SIGGRAPH Asia 2024) — proves director/screenwriter/actor/
  cinematographer role separation improves output over a single agent.
- **AniME** (SIGGRAPH Asia 2025) — proves this crew structure works specifically
  for 2D/anime production and can be built on MCP tool calls.
- **"Why Do Multi-Agent LLM Systems Fail?"** (arXiv 2503.13657) — most multi-agent
  failures are coordination failures (bad handoffs, unverified outputs), not any
  single agent being wrong. This is why the rules below exist.

## Tech stack

| Layer | Tool |
|---|---|
| Character rigging | DragonBones (free/open) or Spine (free runtime) |
| Environment/background art | Layered art assets, code-positioned |
| Animation/posing | DragonBones/Spine runtime API, driven by code |
| Camera / composition | Multiplane technique (layered depth + code-driven pan/zoom) |
| Lighting | Compositing (color grade, gradient overlays) — no physics sim |
| Lip sync | LipKit / Rhubarb-based tools (work on 2D sprite sheets) |
| Voice / TTS | ChatTTS or similar |
| Final assembly / editing | Remotion (React → MP4) |
| Agent orchestration | Claude (via Claude Code), MCP tool servers per stage |

## Pipeline stages (agents), in build order

1. **Script & Story Agent** — idea → structured scene outline → dialogue
2. **Character Design Agent** — selects/configures rigged 2D characters
3. **Environment/Art Agent** — builds backgrounds and staging layout
4. **Cinematography Agent** — shot list, camera framing, multiplane camera moves
5. **Animation/Performance Agent** — drives rig poses/motion per shot
6. **Lighting Agent** — color grade, mood, time-of-day compositing pass
7. **Audio Agent** — voice (TTS), lip sync, music, SFX
8. **Editing Agent** — assembles shots + audio into final cut via Remotion
9. **Director Agent** — coordinates all of the above, holds the shared "scene
   state," makes final calls when other agents disagree (built last, since it
   depends on every other stage existing first)

> Note: Director is listed last intentionally — see Rule 1 in
> `CLAUDE.md`. You cannot orchestrate stages that don't exist yet.

## Repository layout

```
2d-agentic-film-project/
├── README.md                  <- this file
├── CLAUDE.md                  <- instructions Claude must follow every session
├── ARCHITECTURE.md            <- living design-decision log (Rule 5)
├── docs/
│   └── decisions/              <- optional: one file per major decision, linked from ARCHITECTURE.md
├── stages/
│   ├── 01-script-story/
│   │   ├── src/
│   │   ├── tests/
│   │   ├── outputs/
│   │   └── STAGE.md
│   ├── 02-character-design/
│   │   ├── src/
│   │   ├── tests/
│   │   ├── outputs/
│   │   └── STAGE.md
│   ├── 03-environment-art/
│   │   ├── src/
│   │   ├── tests/
│   │   ├── outputs/
│   │   └── STAGE.md
│   ├── 04-cinematography/
│   │   ├── src/
│   │   ├── tests/
│   │   ├── outputs/
│   │   └── STAGE.md
│   ├── 05-animation-performance/
│   │   ├── src/
│   │   ├── tests/
│   │   ├── outputs/
│   │   └── STAGE.md
│   ├── 06-lighting/
│   │   ├── src/
│   │   ├── tests/
│   │   ├── outputs/
│   │   └── STAGE.md
│   ├── 07-audio/
│   │   ├── src/
│   │   ├── tests/
│   │   ├── outputs/
│   │   └── STAGE.md
│   ├── 08-editing/
│   │   ├── src/
│   │   ├── tests/
│   │   ├── outputs/
│   │   └── STAGE.md
│   └── 09-director-orchestrator/
│       ├── src/
│       ├── tests/
│       ├── outputs/
│       └── STAGE.md
└── shared/
    ├── scene_state_schema/     <- the shared data contract all stages read/write
    └── mcp_servers/            <- MCP tool wrappers, one subfolder per external tool
```

## How a stage moves forward

Each stage folder is self-contained and independently runnable. A stage is
considered "done" only when:

1. Its code lives entirely inside its own `stages/NN-name/` folder.
2. It has tests in `stages/NN-name/tests/` that pass on its own, with no
   dependency on any other stage's code.
3. It produces sample output(s) into `stages/NN-name/outputs/`.
4. A human has reviewed the output(s) and explicitly approved moving on
   (see Rule 4 in `CLAUDE.md`).
5. `STAGE.md` inside that folder is filled in (see template below).
6. Any deviation from the original plan for that stage is reflected in
   `ARCHITECTURE.md` (Rule 5).

See `CLAUDE.md` for the full rule set Claude must follow while building this.
