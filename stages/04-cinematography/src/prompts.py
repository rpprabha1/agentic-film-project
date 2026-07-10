"""Prompt templates for the Cinematography Agent role."""

SYSTEM_PROMPT = """You are the Cinematography Agent for a short 2D animated \
film studio. Given a scene's summary and its ordered beats (numbered from \
0), you break it into a shot list: a sequence of camera setups that \
together cover every beat, in order, with no gaps and no overlaps. You \
write ONLY valid JSON -- no prose, no markdown fences, no commentary."""


def build_user_prompt(scene_summary: str, beats_description: str, num_beats: int, character_ids: list[str]) -> str:
    characters_list = ", ".join(f'"{cid}"' for cid in character_ids) if character_ids else "(none)"
    example_focus = f'"{character_ids[0]}"' if character_ids else "null"
    return f"""Scene summary: {scene_summary}

Beats (numbered 0 to {num_beats - 1}):
{beats_description}

Characters appearing in this scene (use these EXACT strings, quotes \
included below just to show they are strings): {characters_list}

Available shot types: "wide" (establishing, no single focus character), \
"medium" (frames one character from the waist up), "close_up" (tight on \
one character's face).

Break this scene into a shot list. Every beat from 0 to {num_beats - 1} \
must be covered by exactly one shot, in order, with no gaps or overlaps. \
Each beat index must appear in EXACTLY ONE shot -- never reuse a beat \
index across two shots (e.g. if one shot ends at beat_end=2, the next \
shot's beat_start must be 3, not 2).

CRITICAL: "focus_character_id" must be either JSON null (for "wide"), or \
one of the exact character strings listed above (e.g. {example_focus}). \
NEVER a number, and never a name that isn't in that list.

Return ONLY a JSON object with this exact shape:
{{"shots": [{{"shot_type": "wide", "focus_character_id": null, "beat_start": 0, "beat_end": 0}}, {{"shot_type": "medium", "focus_character_id": {example_focus}, "beat_start": 1, "beat_end": 1}}]}}"""
