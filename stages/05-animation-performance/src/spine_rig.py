"""A from-scratch, partial Spine 2D runtime -- renders the "Dark Assassin"
humanoid rig's actual bone skeleton (forward kinematics + 2-bone IK +
per-vertex weighted mesh skinning) live. This is the humanoid archetype's
primary rendering path in `build_performance.py` (see ARCHITECTURE.md's
"Spine skeletal renderer adopted" entry); Stage 02's pre-rendered
`frame_sets` baked frames remain as a fallback for any rig without a Spine
skeleton reference.

The real skeleton uses IK constraints for both legs and both arms, and
every visible part is a per-vertex weighted mesh (not a rigid image),
which is why this needs a real (partial) Spine runtime rather than a
simple rotate-and-paste compositor like `rig_loader.py`/`posing.py` use
for the bird archetype.

Deliberately NOT implemented (scope cut, see ARCHITECTURE.md):
- `deform` timelines (small manual per-vertex tweaks, e.g. collar wrinkle
  animation) -- meshes are rendered from bone skinning only.
- IK `stretch`/`compress` and animated IK `mix`/`bendPositive` timelines --
  only the static (setup) IK constraint parameters are used.
- Bezier keyframe easing curves -- all interpolation is linear.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw

from spine_atlas import AtlasRegion, extract_region_image, parse_atlas


class Bone:
    def __init__(self, name: str, parent: Optional[str], x: float, y: float, rotation: float, scale_x: float, scale_y: float, shear_x: float, shear_y: float, length: float):
        self.name = name
        self.parent = parent
        self.x = x
        self.y = y
        self.rotation = rotation
        self.scale_x = scale_x
        self.scale_y = scale_y
        self.shear_x = shear_x
        self.shear_y = shear_y
        self.length = length


class IkConstraint:
    def __init__(self, name: str, bones: list[str], target: str, bend_positive: bool):
        self.name = name
        self.bones = bones  # 1 or 2 bone names, parent-to-child order
        self.target = target
        self.bend_positive = bend_positive


class SpineSkeleton:
    def __init__(self, bones: list[Bone], bones_by_index: list[str], slots_order: list[tuple[str, str]], attachments: dict[str, dict], ik_constraints: list[IkConstraint], animations: dict, bbox: tuple[float, float, float, float]):
        self.bones = {b.name: b for b in bones}
        self.bone_order = [b.name for b in bones]  # parent-before-child, as authored
        self.bones_by_index = bones_by_index  # index -> bone name, for mesh vertex bone refs
        self.slots_order = slots_order  # [(slot_name, attachment_name), ...] back-to-front, attachment may be None
        self.attachments = attachments  # attachment_name -> mesh dict (uvs, triangles, vertices, width, height)
        self.ik_constraints = ik_constraints
        self.animations = animations
        self.bbox = bbox  # (x, y, width, height) in world space, setup pose, from the skeleton JSON's own header


def canvas_size_and_origin(skeleton: SpineSkeleton, padding: int = 20) -> tuple[tuple[int, int], tuple[float, float]]:
    """A canvas big enough for the setup-pose bounding box (animated poses
    can extend slightly beyond it; `padding` covers normal idle/walk/attack
    sway) and the world-to-canvas origin offset `render_pose` expects."""
    x, y, width, height = skeleton.bbox
    canvas_w = int(math.ceil(width)) + padding * 2
    canvas_h = int(math.ceil(height)) + padding * 2
    origin = (-x + padding, y + height + padding)
    return (canvas_w, canvas_h), origin


def animation_duration(skeleton: SpineSkeleton, animation_name: str) -> float:
    anim = skeleton.animations.get(animation_name, {})
    max_time = 0.0
    for timelines in anim.get("bones", {}).values():
        for keys in timelines.values():
            for key in keys:
                max_time = max(max_time, key.get("time", 0.0))
    return max_time


def load_skeleton(json_path: Path) -> SpineSkeleton:
    import json

    data = json.loads(json_path.read_text(encoding="utf-8"))

    bones = []
    bones_by_index = []
    for b in data["bones"]:
        bones.append(
            Bone(
                name=b["name"],
                parent=b.get("parent"),
                x=b.get("x", 0.0),
                y=b.get("y", 0.0),
                rotation=b.get("rotation", 0.0),
                scale_x=b.get("scaleX", 1.0),
                scale_y=b.get("scaleY", 1.0),
                shear_x=b.get("shearX", 0.0),
                shear_y=b.get("shearY", 0.0),
                length=b.get("length", 0.0),
            )
        )
        bones_by_index.append(b["name"])

    slots_order = [(s["name"], s.get("attachment")) for s in data["slots"]]

    attachments: dict[str, dict] = {}
    for slot_attachments in data["skins"][0]["attachments"].values():
        for att_name, att in slot_attachments.items():
            attachments[att_name] = att

    ik_constraints = [
        IkConstraint(name=ik["name"], bones=ik["bones"], target=ik["target"], bend_positive=ik.get("bendPositive", True))
        for ik in data.get("ik", [])
    ]

    sk = data["skeleton"]
    bbox = (sk["x"], sk["y"], sk["width"], sk["height"])

    return SpineSkeleton(bones, bones_by_index, slots_order, attachments, ik_constraints, data.get("animations", {}), bbox)


def _interpolate(keys: list[dict], time: float, value_keys: tuple[str, ...], defaults: dict[str, float]) -> dict[str, float]:
    if not keys:
        return dict(defaults)

    times = [k.get("time", 0.0) for k in keys]
    if time <= times[0]:
        k = keys[0]
        return {vk: k.get(vk, defaults[vk]) for vk in value_keys}
    if time >= times[-1]:
        k = keys[-1]
        return {vk: k.get(vk, defaults[vk]) for vk in value_keys}

    for idx in range(len(times) - 1):
        if times[idx] <= time <= times[idx + 1]:
            k0, k1 = keys[idx], keys[idx + 1]
            span = times[idx + 1] - times[idx]
            frac = 0.0 if span == 0 else (time - times[idx]) / span
            result = {}
            for vk in value_keys:
                v0 = k0.get(vk, defaults[vk])
                v1 = k1.get(vk, defaults[vk])
                result[vk] = v0 + (v1 - v0) * frac
            return result

    return dict(defaults)


def evaluate_bone_locals(skeleton: SpineSkeleton, animation_name: str, time: float) -> dict[str, dict[str, float]]:
    """Setup pose + animation-timeline delta/factor for every bone, at `time`
    seconds into `animation_name` (or setup pose alone if unanimated)."""
    anim = skeleton.animations.get(animation_name, {})
    bone_timelines = anim.get("bones", {})

    locals_: dict[str, dict[str, float]] = {}
    for name, bone in skeleton.bones.items():
        rotation = bone.rotation
        x, y = bone.x, bone.y
        scale_x, scale_y = bone.scale_x, bone.scale_y
        shear_x, shear_y = bone.shear_x, bone.shear_y

        timelines = bone_timelines.get(name, {})
        if "rotate" in timelines:
            d = _interpolate(timelines["rotate"], time, ("angle",), {"angle": 0.0})
            rotation += d["angle"]
        if "translate" in timelines:
            d = _interpolate(timelines["translate"], time, ("x", "y"), {"x": 0.0, "y": 0.0})
            x += d["x"]
            y += d["y"]
        if "scale" in timelines:
            d = _interpolate(timelines["scale"], time, ("x", "y"), {"x": 1.0, "y": 1.0})
            scale_x *= d["x"]
            scale_y *= d["y"]
        if "shear" in timelines:
            d = _interpolate(timelines["shear"], time, ("x", "y"), {"x": 0.0, "y": 0.0})
            shear_x += d["x"]
            shear_y += d["y"]

        locals_[name] = {
            "x": x, "y": y, "rotation": rotation,
            "scale_x": scale_x, "scale_y": scale_y,
            "shear_x": shear_x, "shear_y": shear_y,
        }
    return locals_


World = tuple[float, float, float, float, float, float]  # a, b, c, d, worldX, worldY


def compute_world_transforms(skeleton: SpineSkeleton, locals_: dict[str, dict[str, float]]) -> dict[str, World]:
    worlds: dict[str, World] = {}
    for name in skeleton.bone_order:
        bone = skeleton.bones[name]
        loc = locals_[name]
        rot_x = math.radians(loc["rotation"] + loc["shear_x"])
        rot_y = math.radians(loc["rotation"] + 90 + loc["shear_y"])
        la = math.cos(rot_x) * loc["scale_x"]
        lc = math.sin(rot_x) * loc["scale_x"]
        lb = math.cos(rot_y) * loc["scale_y"]
        ld = math.sin(rot_y) * loc["scale_y"]

        if bone.parent is None:
            worlds[name] = (la, lb, lc, ld, loc["x"], loc["y"])
            continue

        pa, pb, pc, pd, pwx, pwy = worlds[bone.parent]
        world_x = pa * loc["x"] + pb * loc["y"] + pwx
        world_y = pc * loc["x"] + pd * loc["y"] + pwy
        a = la * pa + lb * pc
        b = la * pb + lb * pd
        c = lc * pa + ld * pc
        d = lc * pb + ld * pd
        worlds[name] = (a, b, c, d, world_x, world_y)
    return worlds


def _world_angle(world: World) -> float:
    a, _b, c, _d = world[0], world[1], world[2], world[3]
    return math.atan2(c, a)


def solve_ik(skeleton: SpineSkeleton, locals_: dict[str, dict[str, float]], worlds_pre_ik: dict[str, World]) -> None:
    """Mutate `locals_` rotations for each IK constraint's 1-2 bones, using
    `worlds_pre_ik` (a full FK pass computed *without* any IK correction) to
    read parent transforms and target positions. Two-bone-chain-only (no
    single-bone IK, not needed by this rig); no stretch/compress."""
    for ik in skeleton.ik_constraints:
        target_world = worlds_pre_ik[ik.target]
        target_x, target_y = target_world[4], target_world[5]

        if len(ik.bones) == 1:
            bone_name = ik.bones[0]
            bone = skeleton.bones[bone_name]
            parent_world = worlds_pre_ik[bone.parent] if bone.parent else (1, 0, 0, 1, 0, 0)
            pa, pb, pc, pd, pwx, pwy = parent_world
            origin_x = pa * locals_[bone_name]["x"] + pb * locals_[bone_name]["y"] + pwx
            origin_y = pc * locals_[bone_name]["x"] + pd * locals_[bone_name]["y"] + pwy
            world_angle = math.degrees(math.atan2(target_y - origin_y, target_x - origin_x))
            parent_angle = math.degrees(_world_angle(parent_world))
            locals_[bone_name]["rotation"] = world_angle - parent_angle
            continue

        bone1_name, bone2_name = ik.bones
        bone1 = skeleton.bones[bone1_name]
        parent_world = worlds_pre_ik[bone1.parent] if bone1.parent else (1, 0, 0, 1, 0, 0)
        pa, pb, pc, pd, pwx, pwy = parent_world
        origin_x = pa * locals_[bone1_name]["x"] + pb * locals_[bone1_name]["y"] + pwx
        origin_y = pc * locals_[bone1_name]["x"] + pd * locals_[bone1_name]["y"] + pwy

        len1 = bone1.length * locals_[bone1_name]["scale_x"]
        len2 = skeleton.bones[bone2_name].length * locals_[bone2_name]["scale_x"]

        dx = target_x - origin_x
        dy = target_y - origin_y
        dist = math.hypot(dx, dy)
        if len1 + len2 > 0:
            dist = max(abs(len1 - len2), min(dist, len1 + len2))
        dist = max(dist, 1e-6)  # avoid division by zero when bones are degenerate

        cos_a = (len1 * len1 + dist * dist - len2 * len2) / (2 * len1 * dist) if len1 > 0 and dist > 0 else 1.0
        angle_a = math.degrees(math.acos(max(-1.0, min(1.0, cos_a))))

        base_angle = math.degrees(math.atan2(dy, dx))
        bend_sign = 1.0 if ik.bend_positive else -1.0

        world_rot1 = base_angle + bend_sign * angle_a

        # Bone1's tip (the joint) is now fixed; by construction (law of
        # cosines above) it is exactly `len2` from the target, so bone2 can
        # just point straight at the target -- no separate angle-B/sign
        # bookkeeping needed, and no way for it to end up inconsistent.
        joint_x = origin_x + len1 * math.cos(math.radians(world_rot1))
        joint_y = origin_y + len1 * math.sin(math.radians(world_rot1))
        world_rot2 = math.degrees(math.atan2(target_y - joint_y, target_x - joint_x))

        parent_angle = math.degrees(_world_angle(parent_world))
        locals_[bone1_name]["rotation"] = world_rot1 - parent_angle
        locals_[bone2_name]["rotation"] = world_rot2 - world_rot1


def evaluate_pose(skeleton: SpineSkeleton, animation_name: str, time: float) -> dict[str, World]:
    locals_ = evaluate_bone_locals(skeleton, animation_name, time)
    worlds_pre_ik = compute_world_transforms(skeleton, locals_)
    solve_ik(skeleton, locals_, worlds_pre_ik)
    return compute_world_transforms(skeleton, locals_)


def _vertex_world_position(vertex_weights: list[tuple[int, float, float, float]], skeleton: SpineSkeleton, worlds: dict[str, World]) -> tuple[float, float]:
    wx = wy = 0.0
    for bone_index, lx, ly, weight in vertex_weights:
        bone_name = skeleton.bones_by_index[bone_index]
        a, b, c, d, bwx, bwy = worlds[bone_name]
        wx += weight * (a * lx + b * ly + bwx)
        wy += weight * (c * lx + d * ly + bwy)
    return wx, wy


def _parse_mesh_vertices(raw_vertices: list[float], num_verts: int) -> list[list[tuple[int, float, float, float]]]:
    parsed: list[list[tuple[int, float, float, float]]] = []
    i = 0
    for _ in range(num_verts):
        num_bones = int(raw_vertices[i])
        i += 1
        entries = []
        for _ in range(num_bones):
            bone_index = int(raw_vertices[i])
            lx, ly, weight = raw_vertices[i + 1], raw_vertices[i + 2], raw_vertices[i + 3]
            i += 4
            entries.append((bone_index, lx, ly, weight))
        parsed.append(entries)
    return parsed


def _affine_from_points(src: list[tuple[float, float]], dst: list[tuple[float, float]]) -> Optional[tuple[float, ...]]:
    """Solve for (a,b,c,d,e,f) such that dst_i = (a*sx+b*sy+c, d*sx+e*sy+f)
    for the 3 correspondences, i.e. the SOURCE->DEST affine map."""
    (sx0, sy0), (sx1, sy1), (sx2, sy2) = src
    (dx0, dy0), (dx1, dy1), (dx2, dy2) = dst

    denom = (sx0 * (sy1 - sy2) - sy0 * (sx1 - sx2) + (sx1 * sy2 - sx2 * sy1))
    if abs(denom) < 1e-9:
        return None

    def solve_row(d0: float, d1: float, d2: float) -> tuple[float, float, float]:
        a = (d0 * (sy1 - sy2) - sy0 * (d1 - d2) + (d1 * sy2 - d2 * sy1)) / denom
        b = (sx0 * (d1 - d2) - d0 * (sx1 - sx2) + (sx1 * d2 - sx2 * d1)) / denom
        c = (sx0 * (sy1 * d2 - sy2 * d1) - sy0 * (sx1 * d2 - sx2 * d1) + (sx1 * sy2 - sx2 * sy1) * d0) / denom
        return a, b, c

    a, b, c = solve_row(dx0, dx1, dx2)
    d, e, f = solve_row(dy0, dy1, dy2)
    return a, b, c, d, e, f


def _invert_affine(m: tuple[float, ...]) -> Optional[tuple[float, ...]]:
    a, b, c, d, e, f = m
    det = a * e - b * d
    if abs(det) < 1e-9:
        return None
    ia = e / det
    ib = -b / det
    ic = (b * f - c * e) / det
    id_ = -d / det
    ie = a / det
    if_ = (c * d - a * f) / det
    return ia, ib, ic, id_, ie, if_


def render_pose(
    skeleton: SpineSkeleton,
    worlds: dict[str, World],
    atlas_regions: dict[str, AtlasRegion],
    atlas_image: Image.Image,
    canvas_size: tuple[int, int],
    origin: tuple[float, float],
) -> Image.Image:
    """Render every slot's mesh attachment, back-to-front, onto a canvas of
    `canvas_size`, with world-space `origin` mapped to canvas pixel (0,0)
    (world +y is up, canvas +y is down, so this flips y)."""
    canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    canvas_w, canvas_h = canvas_size
    origin_x, origin_y = origin

    region_textures: dict[str, Image.Image] = {}

    for slot_name, attachment_name in skeleton.slots_order:
        if attachment_name is None or attachment_name not in skeleton.attachments:
            continue
        mesh = skeleton.attachments[attachment_name]
        if mesh.get("type") != "mesh":
            continue

        if attachment_name not in region_textures:
            region = atlas_regions[attachment_name]
            region_textures[attachment_name] = extract_region_image(atlas_image, region)
        texture = region_textures[attachment_name]

        uvs = mesh["uvs"]
        num_verts = len(uvs) // 2
        weights = _parse_mesh_vertices(mesh["vertices"], num_verts)
        world_positions = [_vertex_world_position(w, skeleton, worlds) for w in weights]

        tex_w, tex_h = mesh["width"], mesh["height"]
        src_points = [(uvs[2 * i] * tex_w, (1 - uvs[2 * i + 1]) * tex_h) for i in range(num_verts)]

        canvas_points = [(origin_x + wx, origin_y - wy) for wx, wy in world_positions]

        triangles = mesh["triangles"]
        for t in range(0, len(triangles), 3):
            i0, i1, i2 = triangles[t], triangles[t + 1], triangles[t + 2]
            dst_tri = [canvas_points[i0], canvas_points[i1], canvas_points[i2]]

            min_x = max(0, int(math.floor(min(p[0] for p in dst_tri))))
            min_y = max(0, int(math.floor(min(p[1] for p in dst_tri))))
            max_x = min(canvas_w, int(math.ceil(max(p[0] for p in dst_tri))) + 1)
            max_y = min(canvas_h, int(math.ceil(max(p[1] for p in dst_tri))) + 1)
            box_w, box_h = max_x - min_x, max_y - min_y
            if box_w <= 0 or box_h <= 0:
                continue

            src_tri = [src_points[i0], src_points[i1], src_points[i2]]
            src_to_dst = _affine_from_points(src_tri, dst_tri)
            if src_to_dst is None:
                continue
            dst_to_src = _invert_affine(src_to_dst)
            if dst_to_src is None:
                continue
            a, b, c, d, e, f = dst_to_src
            # Shift so the box-local (0,0) maps like the full-canvas coefficients did at (min_x, min_y).
            c_shifted = a * min_x + b * min_y + c
            f_shifted = d * min_x + e * min_y + f

            try:
                warped = texture.transform((box_w, box_h), Image.AFFINE, (a, b, c_shifted, d, e, f_shifted), resample=Image.BILINEAR)
            except (ValueError, ZeroDivisionError):
                continue

            mask = Image.new("L", (box_w, box_h), 0)
            local_tri = [(p[0] - min_x, p[1] - min_y) for p in dst_tri]
            ImageDraw.Draw(mask).polygon(local_tri, fill=255)

            combined_mask = Image.composite(warped.split()[3], Image.new("L", (box_w, box_h), 0), mask)
            canvas.paste(warped, (min_x, min_y), combined_mask)

    return canvas
