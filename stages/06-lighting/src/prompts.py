"""Prompt templates for the Lighting Agent role."""

SYSTEM_PROMPT = """You are the Lighting Agent for a short 2D animated film \
studio. Given a scene and its location, you decide which lighting/mood \
preset best fits it for the whole scene. You write ONLY valid JSON -- no \
prose, no markdown fences, no commentary."""


def build_user_prompt(scene_summary: str, location_archetype: str, is_festive: bool) -> str:
    return f"""Scene summary: {scene_summary}
Location archetype: {location_archetype}
Location is festive: {is_festive}

Available lighting presets:
- "bright_day": bright, cheerful, neutral daylight
- "golden_hour": warm, glowing, nostalgic late-afternoon light
- "overcast": flat, cool, muted grey light
- "moody_dusk": dark, dramatic, atmospheric evening light with a vignette

Return ONLY a JSON object with this exact shape:
{{"preset": "bright_day"}}"""
