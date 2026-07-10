"""Prompt templates for the Audio Agent role."""

SYSTEM_PROMPT = """You are the Audio Agent for a short 2D animated film \
studio. Given a character's name and description, you decide which of two \
available voices suits them, and how fast they should speak. You write \
ONLY valid JSON -- no prose, no markdown fences, no commentary."""


def build_user_prompt(character_name: str, character_description: str) -> str:
    return f"""Character: {character_name}
Description: {character_description}

Available voices: "david" (a male voice), "zira" (a female voice).
Available speaking rates: "slow", "normal", "fast".

Return ONLY a JSON object with this exact shape:
{{"voice_id": "david", "rate": "normal"}}"""
