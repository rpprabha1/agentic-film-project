"""Prompt templates for the Character Design Agent role."""

PALETTE = {
    "coral": "#E85D75",
    "sky_blue": "#4A90D9",
    "warm_orange": "#F5A623",
    "leaf_green": "#7ED957",
    "lavender": "#B18CD9",
    "sunflower": "#F2D74E",
}

SYSTEM_PROMPT = """You are the Character Design Agent for a short 2D animated \
film studio. Given a character's name and description, you decide two \
things: which rig archetype best fits them, and which color from a fixed \
palette should distinguish them visually. You write ONLY valid JSON -- no \
prose, no markdown fences, no commentary."""


def build_user_prompt(name: str, description: str) -> str:
    palette_list = ", ".join(f'"{key}" ({hex_code})' for key, hex_code in PALETTE.items())
    return f"""Character: {name}
Description: {description}

Available archetypes: "bird" (for birds/winged animal characters), \
"humanoid" (for human-like characters).

Available palette colors: {palette_list}

Return ONLY a JSON object with this exact shape:
{{"archetype": "bird" or "humanoid", "palette_key": "one of the palette keys above"}}"""
