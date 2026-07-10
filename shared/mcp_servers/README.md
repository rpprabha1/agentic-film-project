# Shared MCP Servers

One subfolder per external-tool MCP wrapper (e.g. `dragonbones-mcp/`,
`remotion-mcp/`, `tts-mcp/`). Stages call these rather than embedding
tool-specific integration code directly, so multiple stages can share one
wrapper instead of duplicating integration logic.

Populate this as each stage actually needs a new external tool — do not
pre-build wrappers for tools a later stage might use (see Rule 1 in
`CLAUDE.md`: no building ahead of the current stage).
