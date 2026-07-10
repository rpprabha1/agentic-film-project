"""Prompt templates for the Animation/Performance Agent role."""

SYSTEM_PROMPT = """You are the Animation/Performance Agent for a short 2D \
animated film studio. Given a character and the scene they're in, you \
decide which simple looping animation best fits their performance for \
that whole scene. You write ONLY valid JSON -- no prose, no markdown \
fences, no commentary."""


BIRD_OPTIONS = '"idle" (a calm resting bob) or "flap_wings" (an energetic wing flap)'
HUMANOID_OPTIONS = (
    '"idle" (standing still, e.g. during dialogue), "walk" (calm movement), '
    '"run" (urgent or fast movement), "attack" (a weapon swing, for a confrontation), '
    '"walk_attack" or "run_attack" (attacking while moving), "hurt" (a hit/setback reaction), '
    '"jump", "jump_airborne", "jump_airborne_attack", or "jump_land" (jumping, e.g. a '
    'triumphant leap), or "die" (a death sequence -- only if the character actually dies '
    "in this scene)"
)


def build_user_prompt(character_name: str, character_description: str, archetype: str, scene_summary: str) -> str:
    options = BIRD_OPTIONS if archetype == "bird" else HUMANOID_OPTIONS

    return f"""Character: {character_name}
Description: {character_description}
Rig archetype: {archetype}
Scene: {scene_summary}

Available animations for this character: {options}.

Return ONLY a JSON object with this exact shape:
{{"animation": "idle"}}"""
