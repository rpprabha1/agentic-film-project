import math
from pathlib import Path

from PIL import Image

from spine_atlas import parse_atlas
from spine_rig import (
    Bone,
    IkConstraint,
    SpineSkeleton,
    animation_duration,
    canvas_size_and_origin,
    compute_world_transforms,
    evaluate_bone_locals,
    evaluate_pose,
    load_skeleton,
    render_pose,
    solve_ik,
)

FIXTURES = Path(__file__).parent / "fixtures" / "spine"


def test_load_skeleton_parses_bones_slots_animations():
    skeleton = load_skeleton(FIXTURES / "skeleton.json")
    assert set(skeleton.bones.keys()) == {"root", "bone1"}
    assert skeleton.bone_order == ["root", "bone1"]
    assert skeleton.slots_order == [("square", "square")]
    assert "square" in skeleton.attachments
    assert "test_anim" in skeleton.animations
    assert skeleton.bbox == (0, 0, 10, 10)


def test_evaluate_bone_locals_applies_translate_delta():
    skeleton = load_skeleton(FIXTURES / "skeleton.json")
    locals_start = evaluate_bone_locals(skeleton, "test_anim", 0.0)
    locals_end = evaluate_bone_locals(skeleton, "test_anim", 1.0)
    assert locals_start["bone1"]["x"] == 0
    assert locals_end["bone1"]["x"] == 20


def test_animation_duration_reads_max_keyframe_time():
    skeleton = load_skeleton(FIXTURES / "skeleton.json")
    assert animation_duration(skeleton, "test_anim") == 1.0


def test_compute_world_transforms_translates_child_bone():
    skeleton = load_skeleton(FIXTURES / "skeleton.json")
    locals_ = evaluate_bone_locals(skeleton, "test_anim", 1.0)
    worlds = compute_world_transforms(skeleton, locals_)
    a, b, c, d, wx, wy = worlds["bone1"]
    assert wx == 20
    assert wy == 0
    for actual, expected in zip((a, b, c, d), (1.0, 0.0, 0.0, 1.0)):
        assert math.isclose(actual, expected, abs_tol=1e-9)  # no rotation/scale in this fixture


def test_evaluate_pose_end_to_end_matches_manual_computation():
    skeleton = load_skeleton(FIXTURES / "skeleton.json")
    worlds = evaluate_pose(skeleton, "test_anim", 1.0)
    assert worlds["bone1"][4] == 20


def test_canvas_size_and_origin_uses_skeleton_bbox_with_padding():
    skeleton = load_skeleton(FIXTURES / "skeleton.json")
    (w, h), (ox, oy) = canvas_size_and_origin(skeleton, padding=5)
    assert (w, h) == (20, 20)  # 10 + 5*2
    assert (ox, oy) == (5, 15)  # -x+pad, y+height+pad = -0+5, 0+10+5


def test_render_pose_paints_mesh_at_expected_canvas_location():
    skeleton = load_skeleton(FIXTURES / "skeleton.json")
    regions = parse_atlas(FIXTURES / "atlas.txt")
    texture = Image.open(FIXTURES / "test.png")
    worlds = evaluate_pose(skeleton, "test_anim", 0.0)

    canvas = render_pose(skeleton, worlds, regions, texture, (50, 50), origin=(25.0, 25.0))

    # The 10x10 square attaches to bone1 at world (0,0)-(10,10); canvas_y
    # flips (world +y is up), so it should land around canvas (25-35, 15-25).
    assert canvas.getpixel((30, 20))[3] > 0  # opaque somewhere inside the square
    assert canvas.getpixel((5, 5))[3] == 0  # far corner stays transparent


def test_solve_ik_two_bone_chain_reaches_straight_target():
    bones = [
        Bone("root", None, 0, 0, 0, 1, 1, 0, 0, 0),
        Bone("upper", "root", 0, 0, 0, 1, 1, 0, 0, 10),
        Bone("lower", "upper", 10, 0, 0, 1, 1, 0, 0, 10),
        Bone("target", "root", 20, 0, 0, 1, 1, 0, 0, 0),
    ]
    ik = IkConstraint(name="test_ik", bones=["upper", "lower"], target="target", bend_positive=True)
    skeleton = SpineSkeleton(bones, [b.name for b in bones], [], {}, [ik], {}, (0, 0, 1, 1))

    locals_ = evaluate_bone_locals(skeleton, "missing_anim", 0.0)  # falls back to setup pose
    worlds_pre_ik = compute_world_transforms(skeleton, locals_)
    solve_ik(skeleton, locals_, worlds_pre_ik)
    worlds = compute_world_transforms(skeleton, locals_)

    # Target is exactly len(upper)+len(lower)=20 away in a straight line, so
    # both bones should end up unrotated (angle ~ 0) pointing straight at it.
    assert math.isclose(locals_["upper"]["rotation"], 0.0, abs_tol=1e-3)
    assert math.isclose(locals_["lower"]["rotation"], 0.0, abs_tol=1e-3)
    # And the lower bone's tip should land at the target.
    a, b, c, d, wx, wy = worlds["lower"]
    tip_x = wx + a * 10
    tip_y = wy + c * 10
    assert math.isclose(tip_x, 20.0, abs_tol=1e-2)
    assert math.isclose(tip_y, 0.0, abs_tol=1e-2)


def test_solve_ik_two_bone_chain_bends_for_closer_target():
    bones = [
        Bone("root", None, 0, 0, 0, 1, 1, 0, 0, 0),
        Bone("upper", "root", 0, 0, 0, 1, 1, 0, 0, 10),
        Bone("lower", "upper", 10, 0, 0, 1, 1, 0, 0, 10),
        Bone("target", "root", 14, 0, 0, 1, 1, 0, 0, 0),
    ]
    ik = IkConstraint(name="test_ik", bones=["upper", "lower"], target="target", bend_positive=True)
    skeleton = SpineSkeleton(bones, [b.name for b in bones], [], {}, [ik], {}, (0, 0, 1, 1))

    locals_ = evaluate_bone_locals(skeleton, "missing_anim", 0.0)
    worlds_pre_ik = compute_world_transforms(skeleton, locals_)
    solve_ik(skeleton, locals_, worlds_pre_ik)
    worlds = compute_world_transforms(skeleton, locals_)

    # A closer target forces a bend -- upper bone should rotate away from 0.
    assert abs(locals_["upper"]["rotation"]) > 1.0
    a, b, c, d, wx, wy = worlds["lower"]
    tip_x = wx + a * 10
    tip_y = wy + c * 10
    assert math.isclose(tip_x, 14.0, abs_tol=1e-2)
    assert math.isclose(tip_y, 0.0, abs_tol=1e-2)
