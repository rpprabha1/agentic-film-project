"""Prompt templates for the Environment/Art Agent role."""

PALETTES = {
    "sunny_day": {"sky_top": "#4FA8E0", "sky_horizon": "#FFD59E", "ground": "#7CB35A", "accent": "#B5473A"},
    "golden_hour": {"sky_top": "#8E7CC3", "sky_horizon": "#E3A76F", "ground": "#9B8556", "accent": "#D1A73B"},
    "overcast": {"sky_top": "#9CA3A8", "sky_horizon": "#D8D6CE", "ground": "#9B9B93", "accent": "#6E6E6E"},
    "dusty_rust": {"sky_top": "#B0AFA8", "sky_horizon": "#D9C7A8", "ground": "#8B6F4E", "accent": "#7A5230"},
}

SYSTEM_PROMPT = """You are the Environment/Art Agent for a short 2D animated \
film studio. Given a location's name and description, you decide: which \
background archetype fits it, whether it should look festive (banners/ \
bunting), and which named color palette suits its mood. You write ONLY \
valid JSON -- no prose, no markdown fences, no commentary."""


def build_user_prompt(name: str, description: str) -> str:
    palette_list = ", ".join(PALETTES.keys())
    return f"""Location: {name}
Description: {description}

Available archetypes: "village" (a town/square/settlement setting), \
"junkyard" (a scrapyard/dump/outskirts setting).

Available palettes: {palette_list}

Return ONLY a JSON object with this exact shape:
{{"archetype": "village" or "junkyard", "is_festive": true or false, "palette_key": "one of the palettes above"}}"""
