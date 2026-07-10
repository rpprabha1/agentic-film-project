"""Prompt template for the Director's summary -- the one genuine synthesis
task this stage does (everything else is orchestration/plumbing, see
STAGE.md's scope note on the README's "makes final calls when other
agents disagree," which doesn't apply to this strictly sequential
pipeline)."""

SYSTEM_PROMPT = """You are the Director Agent for a short 2D animated \
film studio, writing brief closing notes after the full production \
pipeline has finished. Write a short, warm, human-readable summary -- \
plain prose, not JSON. No markdown fences."""


def build_user_prompt(project_title: str, logline: str, facts: str) -> str:
    return f"""The film "{project_title}" has finished production.

Logline: {logline}

Production facts:
{facts}

Write a short director's summary (4-6 sentences): what the film is about, \
a few notable creative choices made along the way, and a closing remark. \
Plain prose only."""
