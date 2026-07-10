from functools import partial
from pathlib import Path

from PIL import Image

from posing import compose_scene_frame, paste_character, paste_frame_character, scale_rig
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
    paste_fns = [
        partial(paste_character, rig=rig, mark=(100, 150), animation="idle", num_frames=8),
        partial(paste_character, rig=rig, mark=(200, 150), animation="idle", num_frames=8),
    ]
    frame = compose_scene_frame(background, paste_fns, frame_index=0)
    assert frame.size == background.size
    # somewhere in the canvas the character color should now be present (not pure white everywhere)
    colors = frame.getcolors(maxcolors=100000)
    assert any(color != (255, 255, 255, 255) for _count, color in colors)


def test_compose_scene_frame_supports_pre_rendered_frame_characters():
    background = Image.new("RGBA", (300, 300), (255, 255, 255, 255))
    char_frames = [Image.new("RGBA", (20, 30), (10, 20, 30, 255)) for _ in range(4)]
    paste_fns = [partial(paste_frame_character, frames=char_frames, mark=(150, 200))]

    frame = compose_scene_frame(background, paste_fns, frame_index=1)

    assert frame.size == background.size
    colors = frame.getcolors(maxcolors=100000)
    assert any(color != (255, 255, 255, 255) for _count, color in colors)


def test_paste_frame_character_cycles_through_frames_by_modulo():
    frames = [Image.new("RGBA", (10, 10), (i * 50, 0, 0, 255)) for i in range(4)]
    canvas_a = Image.new("RGBA", (100, 100), (255, 255, 255, 255))
    canvas_b = Image.new("RGBA", (100, 100), (255, 255, 255, 255))

    paste_frame_character(canvas_a, frames, mark=(50, 80), frame_index=1, target_height=10)
    paste_frame_character(canvas_b, frames, mark=(50, 80), frame_index=5, target_height=10)  # 5 % 4 == 1

    assert list(canvas_a.getdata()) == list(canvas_b.getdata())
