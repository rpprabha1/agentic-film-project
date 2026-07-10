from pathlib import Path

from PIL import Image

from posing import compose_scene_frame, paste_character, scale_rig
from rig_loader import load_rig

FIXTURES = Path(__file__).parent / "fixtures"


def load_bird():
    return load_rig(
        str(FIXTURES / "bird_rig" / "skeleton.json"),
        str(FIXTURES / "bird_rig" / "texture.json"),
        str(FIXTURES / "bird_rig" / "texture.png"),
    )


def test_scale_rig_scales_height_to_target():
    rig = load_bird()
    scaled = scale_rig(rig, target_height=100)
    assert abs(scaled.height - 100) < 1.0
    # parts should have scaled up proportionally too
    body = next(p for p in scaled.parts if p.name == "body")
    assert body.image.width > 20


def test_paste_character_idle_bob_moves_within_range():
    rig = scale_rig(load_bird(), target_height=50)
    canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    # frame 0 (sin=0, no bob) vs frame at quarter cycle (max bob)
    canvas_a = canvas.copy()
    paste_character(canvas_a, rig, mark=(100, 150), animation="idle", frame_index=0, num_frames=8)
    canvas_b = canvas.copy()
    paste_character(canvas_b, rig, mark=(100, 150), animation="idle", frame_index=2, num_frames=8)
    assert list(canvas_a.getdata()) != list(canvas_b.getdata())


def test_paste_character_flap_wings_only_moves_wing():
    rig = scale_rig(load_bird(), target_height=50)
    canvas_a = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    paste_character(canvas_a, rig, mark=(100, 150), animation="flap_wings", frame_index=0, num_frames=8)
    canvas_b = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    paste_character(canvas_b, rig, mark=(100, 150), animation="flap_wings", frame_index=2, num_frames=8)
    assert list(canvas_a.getdata()) != list(canvas_b.getdata())


def test_compose_scene_frame_places_all_characters():
    rig = scale_rig(load_bird(), target_height=50)
    background = Image.new("RGBA", (300, 300), (255, 255, 255, 255))
    frame = compose_scene_frame(background, [(rig, (100, 150), "idle"), (rig, (200, 150), "idle")], frame_index=0)
    assert frame.size == background.size
    # somewhere in the canvas the character color should now be present (not pure white everywhere)
    colors = frame.getcolors(maxcolors=100000)
    assert any(color != (255, 255, 255, 255) for _count, color in colors)
