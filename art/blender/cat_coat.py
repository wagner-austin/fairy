"""Smooth point markings and short, swept guard hairs on the studio surface."""

from __future__ import annotations

import math

import bpy
import numpy as np
from bear_groom import Groom, K, _unit, build_fur, fur_material
from bear_mesh import H, make_principled
from cat_anatomy import HEIGHT
from cat_pigment import Pigment
from numpy.typing import NDArray

Field = NDArray[np.float64]


def _coords(p: Field, yaw: float) -> tuple[Field, Field, Field, Field]:
    dx = p[:, 0] * HEIGHT + 673
    depth = p[:, 1] * HEIGHT
    return (
        dx + 351,
        dx * math.cos(yaw) + depth * math.sin(yaw),
        np.abs(depth * math.cos(yaw) - dx * math.sin(yaw)),
        1660 - p[:, 2] * HEIGHT,
    )


class Sleek(Groom):
    """Guide the coat from the nose to the crown, down the limbs and along the spine."""

    tail = False

    def comb(self, boil: int = 0) -> Field:
        """Bend rapidly at the root, preserving fine, almost parallel tips."""
        phase = boil * 0.04
        p = self.root[self.guide] / H
        x, _, _, row = _coords(p, 0)
        if self.tail:
            base = np.column_stack(
                (np.ones(len(p)), p[:, 1] * 0.1, -2.6 * np.exp(-(((x - 1635) / 114) ** 2)))
            )
        else:
            leg = np.clip((row - 1010) / 265, 0, 1)
            base = np.column_stack(
                (
                    1 - 0.95 * leg,
                    p[:, 1] * 1.9,
                    -0.27 - 1.4 * leg + 0.29 * np.cos(x / 103 + row / 85),
                )
            )
            head = np.clip((553 - x) / 124, 0, 1)[:, None]
            base = base * (1 - head) + head * np.column_stack(
                ((x - 136) / 145, p[:, 1] * 10, (709 - row) / 74)
            )
        n = self.normal[self.guide]
        base[:, 2] += 0.13 * np.sin(x / 56 + row / 31 + phase)
        tangent = _unit(base - n * (base * n).sum(axis=1, keepdims=True))
        direction = tangent[self.clump] + 0.092 * self.frizz_dir
        normal = self.normal
        direction = _unit(direction - normal * (direction * normal).sum(axis=1, keepdims=True))
        length = 0.047 * H * self.len_fac * np.where(self.under, self.len_rnd / 0.62, self.len_rnd)
        result = np.empty((self.n, K + 1, 3), dtype=np.float32)
        for i in range(K + 1):
            t = i / K
            lift = 0.155 * (1 - math.exp(-9 * t)) + (0.065 + 0.115 * self.rnd) * t
            result[:, i, :] = self.root + length[:, None] * (
                direction * t + 0.032 * t * t * self.frizz_dir + normal * lift[:, None]
            )
        return result


def _seal(p: Field, yaw: float) -> Field:
    x, a, b, row = _coords(p, yaw)
    head = np.clip((550 - x) / 127, 0, 1) * np.clip((923 - row) / 144, 0, 1)
    bridge = np.exp(-((b / 51) ** 2 + ((row - 672) / 145) ** 2))
    cheek = np.exp(-(((row - 695) / 59) ** 2 + ((a + 102) / 117) ** 2))
    mask = np.clip(0.34 + 0.62 * bridge + 0.57 * cheek + 0.52 * np.clip((-a - 90) / 68, 0, 1), 0, 1)
    ears = np.clip((b - 56) / 47, 0, 1) * np.clip((633 - row) / 67, 0, 1)
    ears = np.maximum(ears, np.clip((564 - row) / 73, 0, 1) * np.clip((b - 38) / 36, 0, 1))
    saddle = np.clip((1190 - row) / 426, 0, 1)
    body = 0.31 + 0.17 * np.clip((x - 589) / 676, 0, 1) + 0.236 * saddle
    body -= 0.12 * np.exp(-(((x - 441) / 170) ** 2 + ((row - 872) / 182) ** 2))
    body += 0.57 * np.clip((row - 1144) / 376, 0, 1)
    return np.clip(np.maximum(body * (1 - head) + head * mask, ears), 0, 1)


def coat(
    obj: bpy.types.Object, count: int, tail: bool, yaw: float, pigment: Pigment | None
) -> None:
    """Attach the surface groom with per-follicle pigmentation and tapered fibres."""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh = obj.data
    coords = np.array([v.co[:] for v in mesh.vertices])
    mesh.attributes.new("rest_position", "FLOAT_VECTOR", "POINT").data.foreach_set(
        "vector", coords.ravel()
    )
    p = coords / H
    x, a, b, row = _coords(p, yaw)
    length = np.full(len(p), 0.36)
    if not tail:
        length = 0.51 - 0.37 * np.clip((row - 1103) / 332, 0, 1)
        length -= 0.36 * np.clip((574 - x) / 204, 0, 1)
        length -= 0.13 * np.clip((671 - row) / 123, 0, 1)
        length[(a < -83) & (np.abs(b - 81) < 41) & (np.abs(row - 654) < 38)] = 0.027
    fields = {"P": p, "mask": np.clip(p[:, 2] * 80, 0, 1), "length": np.maximum(length, 0.035)}
    groom = Sleek(obj, fields, count)
    groom.tail = tail
    base = make_principled("Undercoat", (0.5, 0.35, 0.21), 0.88)
    base.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.11
    mesh.materials.append(base)
    hair = fur_material()
    hair.name = "Seal point"
    for node in hair.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            node.inputs["Sheen Weight"].default_value = 0.024
            node.inputs["Specular IOR Level"].default_value = 0.09
        if node.type == "BSDF_HAIR_PRINCIPLED":
            node.inputs["Roughness"].default_value = 0.275
            node.inputs["Coat"].default_value = 0.21
        if node.type == "MIX_SHADER":
            node.inputs["Fac"].default_value = 0.83
    fur = build_fur(obj, groom, hair)
    radius = fur.data.attributes["radius"].data
    diameters = np.empty(len(radius), dtype=np.float32)
    radius.foreach_get("value", diameters)
    radius.foreach_set("value", diameters * 0.68)
    fur.name = obj.name + " guard hairs"
    for mat, data, domain, points in (
        (base, mesh, "POINT", p),
        (hair, fur.data, "CURVE", groom.root / H),
    ):
        shade = (
            0.84 + 0.15 * np.clip((points[:, 0] * HEIGHT - 356) / 172, 0, 1)
            if tail
            else _seal(points, yaw)
        )
        if pigment is not None and not tail:
            shade = pigment.tint(points, yaw, shade)
        if not tail:
            px, local, across, row = _coords(points, yaw)
            legs = np.clip((row - 1185) / 282, 0, 1)
            shade = np.maximum(shade, 0.93 * legs)
            toes = np.clip((521 - px) / 158, 0, 1) * np.clip((row - 1042) / 68, 0, 1)
            shade = np.maximum(shade, 0.95 * toes)
            shade += 0.064 * np.exp(-(((px - 1030) / 520) ** 2 + ((row - 826) / 344) ** 2))
            ear = np.clip((584 - row) / 96, 0, 1) * np.clip((across - 54) / 35, 0, 1)
            shade = np.maximum(shade, ear * 0.94)
            fold = np.exp(-(((across - 132) / 33) ** 2 + ((row - 507) / 43) ** 2))
            shade -= 0.17 * fold * np.clip(-local / 45, 0, 1)
            shade = np.clip(shade, 0, 1)
        data.attributes.new("seal", "FLOAT", domain).data.foreach_set("value", shade)
        tree = mat.node_tree
        attr = tree.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "seal"
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.54, 0.373, 0.234, 1)
        ramp.color_ramp.elements[1].color = (0.011, 0.006, 0.004, 1)
        ramp.color_ramp.elements.new(0.48).color = (0.114, 0.069, 0.043, 1)
        ramp.color_ramp.elements.new(0.79).color = (0.027, 0.014, 0.009, 1)
        tree.links.new(attr.outputs["Fac"], ramp.inputs["Fac"])
        if mat == base:
            dest = tree.nodes["Principled BSDF"].inputs["Base Color"]
        else:
            old = next(n for n in tree.nodes if n.type == "VALTORGB" and n != ramp)
            dest = old.outputs["Color"].links[0].to_socket
            tree.nodes.remove(old)
        tree.links.new(ramp.outputs["Color"], dest)
