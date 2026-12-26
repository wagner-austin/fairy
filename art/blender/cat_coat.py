"""The cat's short coat: fine undercoat and guard hairs with fixed follicle identity."""

from __future__ import annotations

import bpy
import numpy as np
from bear_groom import K
from cat_fields import BoolField, Field, partner_pull, place_roots, ramp, unit, waves
from cat_head import EAR_IN, EAR_OUT, ear_place, ear_share, tear_duct
from cat_markings import bare, darkness, flat_back, lengths
from cat_pose import Pose
from cat_roots import (
    CoatRoots,
    cup_field,
    fold_smooth_shade,
    measure_partner_gaps,
    pose_hair_flow,
)
from cat_skin import Skin, normals, points

STOPS = (
    (0.00, (0.640, 0.500, 0.365)),
    (0.28, (0.430, 0.298, 0.194)),
    (0.52, (0.190, 0.110, 0.061)),
    (0.76, (0.052, 0.028, 0.0165)),
    (1.00, (0.0062, 0.0046, 0.0042)),
)


def _comb_strands(
    roots: CoatRoots,
    root: Field,
    normal: Field,
    flow: Field,
    metres: Field,
    lay: Field,
    single: BoolField,
    *,
    fade_partners: bool = True,
) -> tuple[Field, Field, Field]:
    """Comb fixed follicles on the posed surface; returns ``(points, strand_size, gather)``."""
    swirl = np.stack([waves(roots.ref_root, 40 + i, 0.050) for i in range(3)], axis=1) * 0.10
    swirl += np.stack([waves(roots.ref_root, 50 + i, 0.014) for i in range(3)], axis=1) * 0.07
    lock = np.random.default_rng(roots.seed + 5).normal(size=(len(roots.guide), 3)) * 0.06
    rng = np.random.default_rng(roots.seed + 6)
    way = flow + swirl + lock[roots.clump] + roots.frizz_dir * 0.025
    way += rng.normal(size=(len(roots.wisps), 3))[roots.wisp] * 0.06
    way = unit(way - normal * (way * normal).sum(axis=1, keepdims=True))
    size = metres * np.where(roots.under, 0.62, 1.0) * (0.80 + 0.30 * roots.rnd)
    size *= 0.82 + 0.36 * roots.clump_rnd[roots.clump]
    tilt = lay * np.where(roots.under, 1.10, 0.92 + 0.18 * roots.rnd)
    tilt *= 0.80 + 0.40 * roots.clump_rnd[roots.clump]
    tilt = np.where(roots.stray, tilt * 1.5, tilt)
    gather = np.where(roots.under, 0.26, 0.46 + 0.30 * roots.rnd) * ramp(metres, 0.003, 0.010)
    gather *= np.where(single, 0.45, 1.0)
    guide_partner = root[roots.guide][roots.clump]
    wisp_partner = root[roots.wisps][roots.wisp]
    if fade_partners:
        toward = 0.12 * partner_pull(root, guide_partner, roots.guide_limit)
        toward += 0.88 * partner_pull(root, wisp_partner, roots.wisp_limit)
    else:
        toward = 0.12 * (guide_partner - root) + 0.88 * (wisp_partner - root)
    toward -= normal * (toward * normal).sum(axis=1, keepdims=True)
    strand_pts = np.empty((roots.count, K + 1, 3), dtype=np.float32)
    here = root.copy()
    strand_pts[:, 0] = here
    for i in range(K):
        t = (i + 0.5) / K
        angle = tilt * (1.0 - 0.66 * t**0.7)
        here = (
            here
            + (way * np.cos(angle)[:, None] + normal * np.sin(angle)[:, None]) * (size / K)[:, None]
        )
        end = (i + 1) / K
        bend = (
            np.where(roots.under, 0.045, 0.018)
            * size
            * np.sin(end * (4.0 + 5.0 * roots.rnd) + 6.28 * roots.rnd)
        )
        strand_pts[:, i + 1] = (
            here + toward * (gather * end**1.7)[:, None] + roots.frizz_dir * (bend * end)[:, None]
        )
    return strand_pts, np.asarray(size, dtype=np.float64), np.asarray(gather, dtype=np.float64)


def _ramp_node(tree: bpy.types.NodeTree, attribute: str) -> bpy.types.Node:
    source = tree.nodes.new("ShaderNodeAttribute")
    source.attribute_name = attribute
    colors = tree.nodes.new("ShaderNodeValToRGB")
    elements = colors.color_ramp.elements
    elements[0].position, elements[0].color = STOPS[0][0], (*STOPS[0][1], 1)
    elements[1].position, elements[1].color = STOPS[-1][0], (*STOPS[-1][1], 1)
    for position, color in STOPS[1:-1]:
        elements.new(position).color = (*color, 1)
    tree.links.new(source.outputs["Fac"], colors.inputs["Fac"])
    return colors


def _math(tree: bpy.types.NodeTree, operation: str, b: float) -> bpy.types.Node:
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = operation
    node.inputs[1].default_value = b
    return node


def dyed_material(name: str) -> bpy.types.Material:
    """Fibres that carry their own dye in the ``ink`` attribute."""
    mat = hair_material(name, (0.5, 0.5, 0.5))
    tree = mat.node_tree
    hair = tree.nodes["Principled Hair BSDF"]  # wool and brushed fibre are dull beside fur
    hair.inputs["Roughness"].default_value, hair.inputs["Radial Roughness"].default_value = 0.6, 0.8
    ink = tree.nodes.new("ShaderNodeAttribute")
    ink.attribute_name = "ink"
    tree.links.new(ink.outputs["Color"], hair.inputs["Color"])
    return mat


def hair_material(name: str, fixed: tuple[float, float, float] | None = None) -> bpy.types.Material:
    """Principled Hair with pigment per follicle, paler tips and varied fibres."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    hair = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    hair.parametrization = "COLOR"
    hair.inputs["Roughness"].default_value = 0.30
    hair.inputs["Radial Roughness"].default_value = 0.42
    hair.inputs["Coat"].default_value = 0.0
    hair.inputs["IOR"].default_value = 1.33
    hair.inputs["Random Roughness"].default_value = 0.25
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(hair.outputs["BSDF"], out.inputs["Surface"])
    if fixed is not None:
        hair.inputs["Color"].default_value = (*fixed, 1)
        return mat
    colors = _ramp_node(tree, "seal")
    fibre = tree.nodes.new("ShaderNodeAttribute")
    fibre.attribute_name = "fibre"
    info = tree.nodes.new("ShaderNodeHairInfo")
    root = tree.nodes.new("ShaderNodeMapRange")
    root.inputs["To Min"].default_value = 0.72
    root.inputs["To Max"].default_value = 1.14
    both = tree.nodes.new("ShaderNodeMath")
    both.operation = "MULTIPLY"
    scale = tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    tree.links.new(info.outputs["Intercept"], root.inputs["Value"])
    tree.links.new(root.outputs["Result"], both.inputs[0])
    tree.links.new(fibre.outputs["Fac"], both.inputs[1])
    tree.links.new(colors.outputs["Color"], scale.inputs[0])
    tree.links.new(both.outputs["Value"], scale.inputs["Scale"])
    tree.links.new(scale.outputs["Vector"], hair.inputs["Color"])
    return mat


def _sleek(mat: bpy.types.Material) -> bpy.types.Material:
    """The gloss of a cat's guard hairs: keratin's own refraction and a narrow highlight."""
    tree = mat.node_tree
    hair = tree.nodes["Principled Hair BSDF"]
    hair.inputs["Roughness"].default_value = 0.22
    hair.inputs["Radial Roughness"].default_value = 0.30
    # The full gloss would lie as a grey haze on the black mask, so it falls with the seal.
    seal = tree.nodes.new("ShaderNodeAttribute")
    seal.attribute_name = "seal"
    gloss = tree.nodes.new("ShaderNodeMapRange")
    for key, value in (("From Min", 0.60), ("From Max", 1.0), ("To Min", 1.42), ("To Max", 1.29)):
        gloss.inputs[key].default_value = value
    tree.links.new(seal.outputs["Fac"], gloss.inputs["Value"])
    tree.links.new(gloss.outputs["Result"], hair.inputs["IOR"])
    hair.inputs["Random Roughness"].default_value = 0.20
    return mat


def _skin_material() -> bpy.types.Material:
    """Skin below the hair, lid margins and the rosy cup of the ear."""
    mat = bpy.data.materials.new("Cat skin")
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    colors = _ramp_node(tree, "seal")
    dim = tree.nodes.new("ShaderNodeVectorMath")
    dim.operation = "SCALE"
    dim.inputs["Scale"].default_value = 0.62
    tree.links.new(colors.outputs["Color"], dim.inputs[0])
    last = dim.outputs["Vector"]
    for attribute, color in (("cup", (0.094, 0.041, 0.026)), ("bare", (0.0060, 0.0046, 0.0044))):
        source = tree.nodes.new("ShaderNodeAttribute")
        source.attribute_name = attribute
        mix = tree.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[7].default_value = (*color, 1)
        tree.links.new(source.outputs["Fac"], mix.inputs[0])
        tree.links.new(last, mix.inputs[6])
        last = mix.outputs[2]
    tree.links.new(last, shader.inputs["Base Color"])
    satin = _math(tree, "MULTIPLY_ADD", -0.16)  # the rim of the lids stays black, not grey
    satin.inputs[2].default_value = 0.20
    tree.links.new(source.outputs["Fac"], satin.inputs[0])
    tree.links.new(satin.outputs["Value"], shader.inputs["Specular IOR Level"])
    gloss = _math(tree, "MULTIPLY_ADD", -0.20)
    gloss.inputs[2].default_value = 0.74
    tree.links.new(source.outputs["Fac"], gloss.inputs[0])
    tree.links.new(gloss.outputs["Value"], shader.inputs["Roughness"])
    shader.inputs["Subsurface Weight"].default_value = 0.12
    shader.inputs["Subsurface Radius"].default_value = (0.004, 0.0015, 0.001)
    grain = tree.nodes.new("ShaderNodeTexVoronoi")
    grain.inputs["Scale"].default_value = 1500
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.0002
    tree.links.new(grain.outputs["Distance"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def strands(
    name: str, points: Field, radius: Field, mat: bpy.types.Material, **curve: Field
) -> bpy.types.Object:
    """Write ``(n, k, 3)`` points as native hair curves with scalar or RGB curve attributes."""
    n, k = points.shape[:2]
    data = bpy.data.hair_curves.new(name)
    data.add_curves([k] * n)
    data.attributes["position"].data.foreach_set("vector", points.astype(np.float32).ravel())
    data.attributes.new("radius", "FLOAT", "POINT").data.foreach_set(
        "value", radius.astype(np.float32).ravel()
    )
    for key, value in curve.items():
        if value.ndim == 2:
            rgba = np.column_stack([value, np.ones(n)]).astype(np.float32)
            data.attributes.new(key, "FLOAT_COLOR", "CURVE").data.foreach_set("color", rgba.ravel())
            continue
        data.attributes.new(key, "FLOAT", "CURVE").data.foreach_set(
            "value", value.astype(np.float32)
        )
    data.materials.append(mat)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def _set_point_attr(mesh: bpy.types.Mesh, key: str, value: Field) -> None:
    attr = mesh.attributes.get(key)
    if attr is None:
        attr = mesh.attributes.new(key, "FLOAT", "POINT")
    attr.data.foreach_set("value", value.astype(np.float32))


def coat(
    skin: Skin,
    roots: CoatRoots,
    seed: int,
    pose: Pose,
    *,
    fade_partners: bool = True,
    metrics: dict[str, int | float] | None = None,
) -> list[bpy.types.Object]:
    """Groom ``skin`` from fixed ``roots`` and return the coat with ear-cup hairs."""
    p, normal = points(skin.obj), normals(skin.obj)
    shade, size = darkness(skin), lengths(skin)
    shade = fold_smooth_shade(skin, p, shade)
    naked = bare(skin)
    _, cup = cup_field(skin, normal)
    duct = tear_duct(skin.skull) * skin.head
    mesh = skin.obj.data
    for key, value in (
        ("seal", shade),
        ("bare", naked * (1 - duct)),
        ("cup", np.maximum(cup, duct)),
    ):
        _set_point_attr(mesh, key, value)
    old_skin_mats = list(mesh.materials)
    mesh.materials.clear()
    mesh.materials.append(_skin_material())
    for mat in old_skin_mats:
        if mat is not None and mat.users == 0:
            bpy.data.materials.remove(mat)

    posed_root, posed_normal = place_roots(p, normal, roots.triangles, roots.tri, roots.bary)
    rows = roots.rows
    hair_flow = pose_hair_flow(skin, p, roots, pose)
    metres = roots.len_fac.copy()
    head, leg, tail = skin.head[rows], skin.leg[rows], skin.tail[rows]
    q = skin.skull[rows]
    # Lying quite flat, the coat of the back would turn black where one looks along its hairs.
    back = ramp(skin.stand[rows, 1], -0.185, -0.130) * (1 - head) * (1 - leg) * (1 - tail)
    lay = 0.125 + 0.035 * head + 0.100 * back * ramp(skin.stand[rows, 2], 0.22, 0.30)
    lay += 0.20 * flat_back(skin.stand[rows]) * (1 - head)
    rng = np.random.default_rng(seed + 9)
    tone = shade[rows] + rng.normal(0, 0.018, roots.count) + np.where(roots.under, 0.06, 0.0)
    # Long streaks along the growth, a few millimetres wide, break the bars into fur.
    ref_hair_flow = roots.ref_flow[rows]
    proj = (roots.ref_root * ref_hair_flow).sum(1, keepdims=True) * 0.8
    run = roots.ref_root - ref_hair_flow * proj
    streak = (
        0.09 * (roots.clump_rnd[roots.clump] - 0.5)
        + rng.normal(0, 0.075, len(roots.wisps))[roots.wisp]
    )
    streak += (0.055 * waves(run, 91, 0.010) + 0.045 * waves(run, 92, 0.005)) * (1 - head)
    tone += streak * (1 - shade[rows] ** 2)
    # What the eye reads as fur are single pale guard hairs, a pixel wide, over a calm ground.
    single = np.asarray((~roots.under) & (rng.random(roots.count) < 0.085), dtype=np.bool_)
    # The mask stays black; on legs, tail and the backs of the ears brown hairs show.
    face = head * (1 - ear_share(q))
    brown = 0.08 + 0.05 * leg + 0.02 * tail
    pale = brown + (0.42 - 0.18 * leg - brown) * ramp(shade[rows], 0.94, 0.60)
    y, z = skin.stand[rows, 1], skin.stand[rows, 2]
    # The face is calm; from the shoulder back the single hairs stand out clear and long.
    clear = (1 - head) * (1 - leg) * (1 - tail) * ramp(y, -0.17, -0.10)
    pale *= 1.0 + 0.25 * clear - 0.40 * head
    tone -= np.where(single, pale, 0)
    tone += np.where(single, 0.0, 0.045 + 0.030 * clear)
    # Longer than the rest they would be all one sees where body and legs turn out of view.
    metres = np.where(single, metres * (0.94 + 0.27 * face), metres)
    # A few long hairs leave the tip of each ear.
    tip = ear_share(q) * ramp(q[:, 2], 0.1045, 0.1070) * head * (roots.rnd < 0.022)
    metres = np.where(tip > 0.5, 0.0085, metres)
    tone = np.where(tip > 0.5, 1.0, tone)
    # Off the sleek flank a few hairs stand up and soften her outline.
    flank = clear * ramp(z, 0.18, 0.22) * ramp(y, 0.14, 0.10)
    stands = (~roots.under) & (rng.random(roots.count) < 0.10)
    lay = lay * np.where(stands, 1 + 1.0 * (1 - flank), 1)
    # On the flank every third single hair is a long one that crosses over the others.
    guard = single * flank * ramp(z, 0.325, 0.300) * (rng.random(roots.count) < 0.34)
    metres = metres * (1 + 0.45 * guard)
    lay = lay * (1 + 0.60 * guard)
    fibre = np.where(single, 1.05 + 0.25 * roots.rnd, 0.95 + 0.08 * roots.rnd)
    t = np.linspace(0, 1, K + 1)
    thick = np.where(roots.under, 0.000066, np.where(single, 0.000170, 0.000096))
    # On the short hair of face and paws only the single ones are wide enough to be told apart.
    thick *= np.clip(size[rows] / 0.012, 0.50 + 0.30 * (face + leg) * single, 1.0)
    if skin.lid_shift.any():
        # Closing stretches the upper lid ~2-3x vertically; restore short-mask length and width
        # on those descending follicles so the closed lid shows velvety fur, not bare skin.
        lid_stretch = ramp(np.linalg.norm(skin.lid_shift[rows], axis=1), 0.0005, 0.0040) * (
            head > 0.5
        )
        metres = metres * (1.0 + 0.95 * lid_stretch)
        thick = thick * (1.0 + 0.45 * lid_stretch)
        lay = lay * (1.0 - 0.15 * lid_stretch)
    radius = thick[:, None] * (1 - 0.86 * t**1.6)[None, :]
    strand_pts, strand_size, gather = _comb_strands(
        roots,
        posed_root,
        posed_normal,
        hair_flow,
        metres,
        lay,
        single,
        fade_partners=fade_partners,
    )
    if metrics is not None:
        chord = np.linalg.norm(
            strand_pts[:, -1, :].astype(np.float64) - strand_pts[:, 0, :].astype(np.float64),
            axis=1,
        )
        # Peak of d * ramp(d, 2*L, L) on [L, 2*L] is 1.0804*L < 1.09*L.
        max_gather = gather * 1.09 * (0.12 * roots.guide_limit + 0.88 * roots.wisp_limit)
        allowed = 1.05 * strand_size + max_gather
        excess = chord - allowed
        worst_idx = int(np.argmax(excess))
        g_partner = posed_root[roots.guide][roots.clump]
        w_partner = posed_root[roots.wisps][roots.wisp]
        g_now = np.linalg.norm(g_partner - posed_root, axis=1)
        w_now = np.linalg.norm(w_partner - posed_root, axis=1)
        g_below = (g_now > 2.0 * roots.guide_ref_dist) & (g_now <= roots.guide_limit)
        w_below = (w_now > 2.0 * roots.wisp_ref_dist) & (w_now <= roots.wisp_limit)
        sub_pull = np.where(
            g_below[:, None],
            0.12 * partner_pull(posed_root, g_partner, roots.guide_limit),
            0.0,
        ) + np.where(
            w_below[:, None],
            0.88 * partner_pull(posed_root, w_partner, roots.wisp_limit),
            0.0,
        )
        sub_pull -= posed_normal * (sub_pull * posed_normal).sum(axis=1, keepdims=True)
        tip_shift = np.linalg.norm(sub_pull * gather[:, None], axis=1)
        metrics.update(measure_partner_gaps(roots, posed_root))
        metrics["either_doubled_below_limit"] = int((g_below | w_below).sum())
        metrics["max_tip_shift_below_limit_m"] = float(tip_shift.max())
        metrics["longest_chord_m"] = float(chord.max())
        metrics["longest_strand_size_m"] = float(strand_size[int(np.argmax(chord))])
        metrics["max_allowed_chord_m"] = float(allowed[worst_idx])
        metrics["worst_chord_m"] = float(chord[worst_idx])
        metrics["worst_chord_excess_m"] = float(excess[worst_idx])
        metrics["over_bound_hairs"] = int((excess > 0.0).sum())
    fur = strands(
        "Cat coat",
        strand_pts,
        radius,
        _sleek(hair_material("Seal point hair")),
        seal=np.clip(tone, 0, 1),
        fibre=fibre,
    )
    return [
        fur,
        _ear_tufts(skin, p, normal, roots),
        _ear_fans(skin, p, normal, roots),
    ]


def _ear_fans(skin: Skin, p: Field, normal: Field, roots: CoatRoots) -> bpy.types.Object:
    """Fine brown hairs that sweep from the inner edge of each ear across its cup."""
    across, _ = ear_place(skin.skull)
    pick = roots.fan_pick
    n = len(pick)
    turn = skin.frame[:3, :3]
    way = np.tile(unit(EAR_OUT - EAR_IN) + np.array([0, 0, 0.55]), (n, 1))
    way += roots.fan_jitter
    way[:, 0] *= np.sign(skin.skull[pick, 0])
    way = unit(way @ (turn / np.linalg.norm(turn[:, 0])).T)
    up = normal[pick]
    way = unit(way - up * (way * up).sum(axis=1, keepdims=True))
    room = np.clip((0.85 - across[pick]) / 1.2, 0.15, 1.0)  # none reaches past the outer edge
    size = (roots.fan_size_raw * room)[:, None, None]
    t = np.linspace(0, 1, K + 1)[None, :, None]
    lift = up[:, None] * (0.42 * t - 0.12 * t**2)
    pts = p[pick][:, None] + (way[:, None] * t + lift) * size
    radius = np.tile(0.000050 * (1 - 0.85 * np.linspace(0, 1, K + 1) ** 1.5), (n, 1))
    return strands("Ear fans", pts, radius, hair_material("Ear fans", (0.046, 0.029, 0.020)))


def _ear_tufts(skin: Skin, p: Field, normal: Field, roots: CoatRoots) -> bpy.types.Object:
    pick = roots.tuft_pick
    up = np.array([0.0, -0.25, 0.75])
    outward = np.sign(skin.skull[pick, 0])[:, None] * np.array([1.0, 0, 0])
    turn = skin.frame[:3, :3] / np.linalg.norm(skin.frame[:3, 0])
    way = (up + outward * 0.20 + roots.tuft_jitter) @ turn.T
    way = unit(normal[pick] * 0.55 + way)
    t = np.linspace(0, 1, K + 1)
    sag = np.array([0, -0.15, -0.35])
    pts = (
        p[pick][:, None]
        + (way[:, None] * t[None, :, None] + sag * (t**2)[None, :, None])
        * (roots.tuft_size[:, None, None])
    )
    radius = np.tile(0.000085 * (1 - 0.85 * t**1.5), (len(pick), 1))
    mat = hair_material("Ear furnishings", (0.60, 0.49, 0.37))
    return strands("Ear furnishings", pts, radius, mat)
