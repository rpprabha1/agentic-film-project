"""Prompt templates for the Animation/Performance Agent role."""

SYSTEM_PROMPT = """You are the Animation/Performance Agent for a short 2D \
animated film studio. Given a character and the scene they're in, you \
decide which simple looping animation best fits their performance for \
that whole scene. You write ONLY valid JSON -- no prose, no markdown \
fences, no commentary."""


def build_user_prompt(character_name: str, character_description: str, archetype: str, scene_summary: str) -> str:
    if archetype == "bird":
        options = '"idle" (a calm resting bob) or "flap_wings" (an energetic wing flap)'
    else:
        options = '"idle" (a calm resting bob) -- this is the only option for a non-bird character'

    return f"""Character: {character_name}
Description: {character_description}
Rig archetype: {archetype}
Scene: {scene_summary}

Available animations for this character: {options}.

Return ONLY a JSON object with this exact shape:
{{"animation": "idle"}}"""
