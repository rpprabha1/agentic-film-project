from PIL import Image

from rig_utils import build_skeleton_json, compose_preview, pack_atlas, tint_image


def make_solid(size, color):
    return Image.new("RGBA", size, color)


def test_pack_atlas_dimensions_and_rects():
    parts = [
        ("body", make_solid((10, 20), (255, 255, 255, 255)), (0, 0)),
        ("wing", make_solid((5, 8), (255, 255, 255, 255)), (2, 2)),
    ]
    atlas, texture_json = pack_atlas(parts)

    assert atlas.size == (15, 20)  # widths summed, max height
    assert texture_json["width"] == 15
    assert texture_json["height"] == 20

    body_rect = next(r for r in texture_json["SubTexture"] if r["name"] == "body")
    wing_rect = next(r for r in texture_json["SubTexture"] if r["name"] == "wing")
    assert body_rect == {"name": "body", "x": 0, "y": 0, "width": 10, "height": 20}
    assert wing_rect == {"name": "wing", "x": 10, "y": 0, "width": 5, "height": 8}


def test_build_skeleton_json_structure():
    parts = [
        ("body", make_solid((10, 10), (0, 0, 0, 255)), (0, 0)),
        ("wing", make_solid((5, 5), (0, 0, 0, 255)), (3, 4)),
    ]
    skeleton = build_skeleton_json("bird", parts)

    armature = skeleton["armature"][0]
    assert armature["name"] == "bird"
    bone_names = {b["name"] for b in armature["bone"]}
    assert bone_names == {"root", "body", "wing"}

    wing_bone = next(b for b in armature["bone"] if b["name"] == "wing")
    assert wing_bone["parent"] == "root"
    assert wing_bone["transform"] == {"x": 3, "y": 4}

    slot_names = {s["name"] for s in armature["slot"]}
    assert slot_names == {"body", "wing"}


def test_tint_image_preserves_black_outline_and_shifts_pale_pixel():
    img = Image.new("RGBA", (2, 1), (0, 0, 0, 0))
    img.putpixel((0, 0), (0, 0, 0, 255))       # black outline pixel
    img.putpixel((1, 0), (240, 240, 240, 255))  # pale fill pixel

    tinted = tint_image(img, "#4A90D9")

    assert tinted.getpixel((0, 0))[:3] == (0, 0, 0)  # outline untouched
    r, g, b, a = tinted.getpixel((1, 0))
    assert a == 255
    assert (r, g, b) != (240, 240, 240)  # pale pixel shifted toward target hue
    assert b > r  # target #4A90D9 is blue-dominant


def test_tint_image_preserves_transparency():
    img = Image.new("RGBA", (1, 1), (200, 200, 200, 0))
    tinted = tint_image(img, "#F5A623")
    assert tinted.getpixel((0, 0))[3] == 0


def test_compose_preview_places_parts_at_offsets():
    body = make_solid((4, 4), (255, 0, 0, 255))
    wing = make_solid((2, 2), (0, 255, 0, 255))
    parts = [("body", body, (0, 0)), ("wing", wing, (4, 4))]

    composed = compose_preview(parts)

    assert composed.size == (6, 6)
    assert composed.getpixel((0, 0))[:3] == (255, 0, 0)
    assert composed.getpixel((4, 4))[:3] == (0, 255, 0)
