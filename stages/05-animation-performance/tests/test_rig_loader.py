from pathlib import Path

from rig_loader import load_rig

FIXTURES = Path(__file__).parent / "fixtures"


def test_load_bird_rig_has_body_and_wing_parts():
    rig = load_rig(
        str(FIXTURES / "bird_rig" / "skeleton.json"),
        str(FIXTURES / "bird_rig" / "texture.json"),
        str(FIXTURES / "bird_rig" / "texture.png"),
    )
    names = {p.name for p in rig.parts}
    assert names == {"body", "wing"}

    body = next(p for p in rig.parts if p.name == "body")
    wing = next(p for p in rig.parts if p.name == "wing")
    assert body.image.size == (20, 20)
    assert wing.image.size == (10, 10)
    assert body.offset == (0, 0)
    assert wing.offset == (5, -5)


def test_load_rig_computes_bbox():
    rig = load_rig(
        str(FIXTURES / "bird_rig" / "skeleton.json"),
        str(FIXTURES / "bird_rig" / "texture.json"),
        str(FIXTURES / "bird_rig" / "texture.png"),
    )
    min_x, min_y, max_x, max_y = rig.bbox
    assert (min_x, min_y) == (0, -5)  # min of body(0,0) and wing(5,-5) offsets
    assert (max_x, max_y) == (20, 20)  # max of body(0+20,0+20) and wing(5+10,-5+10)
    assert rig.width == max_x - min_x == 20
    assert rig.height == max_y - min_y == 25


def test_load_humanoid_rig_has_body_and_head_parts():
    rig = load_rig(
        str(FIXTURES / "humanoid_rig" / "skeleton.json"),
        str(FIXTURES / "humanoid_rig" / "texture.json"),
        str(FIXTURES / "humanoid_rig" / "texture.png"),
    )
    names = {p.name for p in rig.parts}
    assert names == {"body", "head"}
