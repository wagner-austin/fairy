"""Numpy-groomed plush fur curves and Cycles shader for the standing bear in Blender 5.0.1.

Roots, tangent comb field, clump guides, undercoat lift, and frizz are computed in numpy
at rest and written to a native Curves object carrying ``surface_uv_coordinate``, so
Blender's ``GeometryNodeDeformCurvesOnSurface`` carries every strand smoothly with the
armature.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
from bear_mesh import H
from mathutils import Vector
from mathutils.kdtree import KDTree

K = 7  # segments per strand


def _vnoise(points: np.ndarray, rng: np.random.Generator, lam: float, k: int = 20) -> np.ndarray:
    """Smooth vector noise of wavelength lam (same units as points), about unit amplitude."""
    w = rng.normal(size=(k, 3))
    scale = (2 * np.pi / lam) * rng.uniform(0.6, 1.4, (k, 1))
    w *= scale / np.linalg.norm(w, axis=1, keepdims=True)
    phase = points @ w.T + rng.uniform(0, 2 * np.pi, k)
    return np.cos(phase) @ rng.normal(size=(k, 3)) * math.sqrt(2.0 / k)


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Groom:
    """Roots and clump assignment are fixed; comb() regenerates point positions for a boil seed."""

    def __init__(
        self,
        obj: bpy.types.Object,
        fields: dict[str, np.ndarray],
        strands: int,
        seed: int = 7,
    ) -> None:
        mesh = obj.data
        rng = np.random.default_rng(seed)
        mesh.calc_loop_triangles()
        nt = len(mesh.loop_triangles)
        tv = np.empty(nt * 3, dtype=np.int32)
        tl = np.empty(nt * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", tv)
        mesh.loop_triangles.foreach_get("loops", tl)
        tv, tl = tv.reshape(nt, 3), tl.reshape(nt, 3)
        nv = len(mesh.vertices)
        verts = fields["P"] * H
        normals = np.empty(nv * 3)
        mesh.vertex_normals.foreach_get("vector", normals)
        normals = normals.reshape(nv, 3)
        uv = np.empty(len(mesh.loops) * 2)
        mesh.uv_layers[0].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)

        a, b, c = verts[tv[:, 0]], verts[tv[:, 1]], verts[tv[:, 2]]
        area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        weights = area * fields["mask"][tv].min(axis=1)
        tri = rng.choice(nt, size=strands, p=weights / weights.sum())
        r1, r2 = np.sqrt(rng.random(strands)), rng.random(strands)
        bary = np.column_stack([1 - r1, r1 * (1 - r2), r1 * r2])[:, :, None]
        self.root = (verts[tv[tri]] * bary).sum(axis=1)
        self.normal = _unit((normals[tv[tri]] * bary).sum(axis=1))
        self.uv = (uv[tl[tri]] * bary).sum(axis=1)
        self.len_fac = (fields["length"][tv[tri]] * bary[:, :, 0]).sum(axis=1)
        self.n = strands
        self.surface_area = float(area.sum())

        ng = int(self.surface_area / (0.0085 * H) ** 2)
        self.guide = rng.choice(strands, size=ng, replace=False)
        kd = KDTree(ng)
        for i, gi in enumerate(self.guide):
            kd.insert(Vector(self.root[gi]), i)
        kd.balance()
        self.clump = np.fromiter(
            (kd.find(Vector(p))[1] for p in self.root),
            dtype=np.int32,
            count=strands,
        )
        self.rnd = rng.random(strands)
        self.clump_rnd = rng.random(ng)
        self.len_rnd = rng.uniform(0.58, 1.15, strands)
        self.frizz_dir = _unit(rng.normal(size=(strands, 3)))
        self.stray = rng.random(strands) < 0.03
        self.under = rng.random(strands) < 0.55
        self.len_rnd = np.where(self.under, 0.62 * self.len_rnd, self.len_rnd)
        self.seed = seed

    def _comb_dirs(self, boil: int) -> tuple[np.ndarray, np.ndarray]:
        """Per-guide tangent comb direction and lay (0 upright .. 1 flat)."""
        rng = np.random.default_rng(self.seed + 1)
        g = self.guide
        p = self.root[g] / H
        nrm = self.normal[g]
        swirl = (
            0.8 * _vnoise(p, rng, 0.22)
            + 0.5 * _vnoise(p, rng, 0.07)
            + 0.56 * rng.normal(size=p.shape)
        )
        field = swirl + np.array([0.0, 0.0, -0.9])
        from_nose = _unit(p - np.array([0.0, -0.24, 0.775]))
        w_head = np.clip((p[:, 2] - 0.70) / 0.04, 0, 1)[:, None]
        field = field * (1 - 0.55 * w_head) + from_nose * 1.15 * w_head
        lay = 0.38 + 0.40 * self.clump_rnd
        if boil:
            brng = np.random.default_rng(1000 + boil)
            touched = np.clip(_vnoise(p, brng, 0.30)[:, 0] * 1.6 - 1.0, 0, 1)[:, None]
            field = (
                field
                + touched * 0.45 * _vnoise(p, brng, 0.09)
                + 0.015 * brng.normal(size=field.shape)
            )
            lay = np.clip(lay + 0.03 * touched[:, 0] * brng.normal(size=lay.shape), 0.3, 0.95)
        tang = field - nrm * (field * nrm).sum(axis=1, keepdims=True)
        return _unit(tang), lay

    def comb(self, boil: int = 0) -> np.ndarray:
        """Strand control points with shape ``(n, K + 1, 3)``."""
        comb, lay = self._comb_dirs(boil)
        nrm = self.normal[self.guide]
        t = (np.arange(K) + 0.5) / K
        s = t**0.75
        dirs = _unit(
            nrm[:, None, :] * (1.0 - lay[:, None] * s[None, :])[:, :, None]
            + comb[:, None, :] * (0.12 + 1.15 * lay[:, None] * s[None, :])[:, :, None]
        )
        zeros = np.zeros((len(nrm), 1, 3))
        spine = np.concatenate([zeros, np.cumsum(dirs, axis=1)], axis=1) / K
        side = np.cross(nrm, comb)
        tt_g = np.linspace(0.0, 1.0, K + 1)
        wave_phase = 6.283 * (1.25 * tt_g[None, :] + self.clump_rnd[:, None] * 7.0)
        wave = 0.07 * tt_g[None, :] * np.sin(wave_phase)
        spine = spine + side[:, None, :] * wave[:, :, None]
        cl = self.clump
        length = (0.047 * H) * self.len_fac * self.len_rnd
        tt = np.linspace(0.0, 1.0, K + 1)
        gather = np.where(self.under, 0.05, 0.14 + 0.26 * self.rnd)
        gather = gather * (1.0 - 0.70 * np.clip((self.root[:, 2] / H - 0.70) / 0.04, 0, 1))
        pull = np.where(self.stray, 0.05, gather)[:, None] * (tt[None, :] ** 1.6)
        groot = self.root[self.guide][cl]
        off = self.root - groot
        lean = np.where(self.under, 0.40, 1.0) * length
        pts = (
            groot[:, None, :]
            + off[:, None, :] * (1.0 - pull)[:, :, None]
            + spine[cl] * lean[:, None, None]
        )
        lift = np.where(self.under, 0.62, 0.0) * length
        pts += self.normal[:, None, :] * (lift[:, None] * tt[None, :])[:, :, None]
        frizz = (
            np.where(self.stray, 0.30, np.where(self.under, 0.20, 0.08))[:, None]
            * length[:, None]
            * tt[None, :] ** 1.5
        )
        wav = np.sin(tt[None, :] * (5.0 + 6.0 * self.rnd[:, None]) + 6.28 * self.rnd[:, None])
        pts += self.frizz_dir[:, None, :] * (frizz * (0.6 + 0.4 * wav))[:, :, None]
        return pts


def build_fur(obj: bpy.types.Object, groom: Groom, mat: bpy.types.Material) -> bpy.types.Object:
    """Create the native Hair Curves object and bind it to the deforming mesh surface."""
    cu = bpy.data.hair_curves.new("BearFur")
    cu.add_curves([K + 1] * groom.n)
    cu.attributes["position"].data.foreach_set("vector", groom.comb(0).ravel())
    tt = np.linspace(0.0, 1.0, K + 1)
    rad = np.tile(0.000095 * (1.0 - 0.7 * tt**1.5), groom.n)
    cu.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", rad)
    cu.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE").data.foreach_set(
        "vector",
        groom.uv.ravel(),
    )
    cu.attributes.new("tuft", "FLOAT", "CURVE").data.foreach_set(
        "value",
        groom.clump_rnd[groom.clump],
    )
    cu.attributes.new("fibre", "FLOAT", "CURVE").data.foreach_set(
        "value",
        np.where(groom.under, 0.70 * groom.rnd, groom.rnd),
    )
    cu.surface = obj
    cu.surface_uv_map = obj.data.uv_layers[0].name
    cu.materials.append(mat)
    fur = bpy.data.objects.new("BearFur", cu)
    bpy.context.collection.objects.link(fur)

    ng = bpy.data.node_groups.new("FurFollowsSurface", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_in, n_out = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
    deform = ng.nodes.new("GeometryNodeDeformCurvesOnSurface")
    ng.links.new(n_in.outputs[0], deform.inputs[0])
    ng.links.new(deform.outputs[0], n_out.inputs[0])
    fur.modifiers.new("FollowSurface", "NODES").node_group = ng
    return fur


def fur_material() -> bpy.types.Material:
    """Build the mixed Principled BSDF / Principled Hair BSDF synthetic plush shader."""
    mat = bpy.data.materials.new("PlushFur")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hair = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    hair.parametrization = "COLOR"
    hair.inputs["Roughness"].default_value = 0.24
    hair.inputs["Radial Roughness"].default_value = 0.45
    hair.inputs["Coat"].default_value = 0.0
    hair.inputs["IOR"].default_value = 1.5
    hair.inputs["Random Roughness"].default_value = 0.2
    info = nt.nodes.new("ShaderNodeHairInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.125, 0.043, 0.015, 1.0)
    ramp.color_ramp.elements[1].color = (0.355, 0.150, 0.058, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    tuft = nt.nodes.new("ShaderNodeAttribute")
    tuft.attribute_name = "tuft"
    vary = nt.nodes.new("ShaderNodeMapRange")
    vary.inputs["To Min"].default_value = 0.76
    vary.inputs["To Max"].default_value = 1.16
    mul = nt.nodes.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.inputs["Fac"].default_value = 1.0
    nt.links.new(info.outputs["Intercept"], ramp.inputs["Fac"])
    fib = nt.nodes.new("ShaderNodeAttribute")
    fib.attribute_name = "fibre"
    fvary = nt.nodes.new("ShaderNodeMapRange")
    fvary.inputs["To Min"].default_value = 0.66
    fvary.inputs["To Max"].default_value = 1.40
    both = nt.nodes.new("ShaderNodeMath")
    both.operation = "MULTIPLY"
    nt.links.new(fib.outputs["Fac"], fvary.inputs["Value"])
    nt.links.new(fvary.outputs["Result"], both.inputs[0])
    nt.links.new(vary.outputs["Result"], both.inputs[1])
    nt.links.new(tuft.outputs["Fac"], vary.inputs["Value"])
    nt.links.new(ramp.outputs["Color"], mul.inputs["Color1"])
    nt.links.new(both.outputs["Value"], mul.inputs["Color2"])
    nt.links.new(mul.outputs["Color"], hair.inputs["Color"])
    fibre = nt.nodes.new("ShaderNodeBsdfPrincipled")
    fibre.inputs["Roughness"].default_value = 0.40
    fibre.inputs["Sheen Weight"].default_value = 0.25
    gain = nt.nodes.new("ShaderNodeMixRGB")
    gain.blend_type = "MULTIPLY"
    gain.inputs["Fac"].default_value = 1.0
    gain.inputs["Color2"].default_value = (1.95, 1.95, 1.95, 1.0)
    nt.links.new(mul.outputs["Color"], gain.inputs["Color1"])
    nt.links.new(gain.outputs["Color"], fibre.inputs["Base Color"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.50
    nt.links.new(fibre.outputs["BSDF"], mix.inputs[1])
    nt.links.new(hair.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat
