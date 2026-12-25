"""The rose fleece print: cat faces, paws, blossoms and leaves, painted in numpy."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from cat_fields import Field

Painter = Callable[[Field, Field, np.random.Generator], tuple[Field, Field]]

ROSE: Field = np.array([0.84, 0.53, 0.48], dtype=np.float64)
NAVY: Field = np.array([0.075, 0.115, 0.23], dtype=np.float64)
CORAL: Field = np.array([0.72, 0.17, 0.12], dtype=np.float64)
TEAL: Field = np.array([0.10, 0.31, 0.32], dtype=np.float64)
COATS: tuple[tuple[Field, Field, Field], ...] = (
    (
        np.array([0.24, 0.29, 0.37], dtype=np.float64),
        np.array([0.075, 0.10, 0.15], dtype=np.float64),
        np.array([0.72, 0.74, 0.76], dtype=np.float64),
    ),
    (
        np.array([0.30, 0.15, 0.075], dtype=np.float64),
        np.array([0.14, 0.06, 0.03], dtype=np.float64),
        np.array([0.84, 0.78, 0.70], dtype=np.float64),
    ),
    (
        np.array([0.50, 0.24, 0.10], dtype=np.float64),
        np.array([0.26, 0.10, 0.04], dtype=np.float64),
        np.array([0.86, 0.80, 0.72], dtype=np.float64),
    ),
)


def _soft(distance: Field, width: float = 0.035) -> Field:
    """Coverage from a signed distance that is negative inside."""
    return np.asarray(np.clip(0.5 - distance / width, 0.0, 1.0), dtype=np.float64)


def _oval(u: Field, v: Field, x: float, y: float, a: float, b: float, turn: float = 0.0) -> Field:
    c, s = float(np.cos(turn)), float(np.sin(turn))
    p = (u - x) * c + (v - y) * s
    q = -(u - x) * s + (v - y) * c
    return np.asarray((np.hypot(p / a, q / b) - 1.0) * min(a, b), dtype=np.float64)


def _paw(u: Field, v: Field, rng: np.random.Generator) -> tuple[Field, Field]:
    shape = np.minimum(_oval(u, v, 0.0, -0.28, 0.46, 0.36), _oval(u, v, 0.0, -0.46, 0.55, 0.22))
    for x, y, t in (
        (-0.60, 0.16, 0.45),
        (-0.22, 0.52, 0.12),
        (0.22, 0.52, -0.12),
        (0.60, 0.16, -0.45),
    ):
        shape = np.minimum(shape, _oval(u, v, x, y, 0.17, 0.26, t))
    ink = NAVY if rng.random() < 0.7 else CORAL
    color = np.asarray(np.broadcast_to(ink, (*u.shape, 3)), dtype=np.float64).copy()
    return color, np.asarray(_soft(shape) * 0.9, dtype=np.float64)


def _flower(u: Field, v: Field, rng: np.random.Generator) -> tuple[Field, Field]:
    _ = rng
    angle = np.arctan2(v, u)
    r = np.hypot(u, v)
    petal = r - (0.52 + 0.30 * np.abs(np.cos(2.5 * angle)))
    color = (
        np.asarray(np.broadcast_to(CORAL, (*u.shape, 3)), dtype=np.float64)
        * (1.25 - 0.45 * r)[..., None]
    )
    heart = _soft(r - 0.17)[..., None]
    center = np.array([0.80, 0.50, 0.16], dtype=np.float64)
    return np.asarray(color * (1.0 - heart) + center * heart, dtype=np.float64), np.asarray(
        _soft(petal) * 0.85, dtype=np.float64
    )


def _leaf(u: Field, v: Field, rng: np.random.Generator) -> tuple[Field, Field]:
    _ = rng
    shape = np.abs(v) - 0.36 * np.sqrt(np.clip(1.0 - u**2, 0.0, 1.0)) * (1.0 - 0.35 * u)
    shape = np.where(np.abs(u) > 0.98, 0.5, shape)
    vein = np.minimum(np.abs(v), np.abs(np.abs(v) - 0.5 * ((u * 3.5) % 1.0) * 0.45))
    color = TEAL * (1.0 + 0.8 * _soft(vein - 0.02, 0.03)[..., None])
    return np.asarray(color, dtype=np.float64), np.asarray(_soft(shape) * 0.85, dtype=np.float64)


def _face(u: Field, v: Field, rng: np.random.Generator) -> tuple[Field, Field]:
    coat, dark, pale = COATS[int(rng.integers(len(COATS)))]
    head = np.minimum(_oval(u, v, 0.0, -0.10, 0.66, 0.56), _oval(u, v, 0.0, -0.32, 0.56, 0.38))
    lean = np.abs(u)
    ear = np.maximum(np.maximum(lean - 0.66, 0.16 - lean), v - (0.34 + 0.92 * (lean - 0.16)))
    ear = np.maximum(ear, 0.1 - v)
    shape = np.minimum(head, ear)
    color = np.asarray(np.broadcast_to(coat, (*u.shape, 3)), dtype=np.float64).copy()

    def lay(mask: Field, ink: Field) -> None:
        nonlocal color
        color = np.asarray(color + (ink - color) * mask[..., None], dtype=np.float64)

    bars = np.abs(((lean + 0.25 * np.abs(v - 0.2)) * 6.0) % 1.0 - 0.5) - 0.16
    lay(_soft(np.maximum(bars, 0.08 - v), 0.08) * 0.85, dark)
    side = np.abs(((v + 0.3 * lean) * 5.5) % 1.0 - 0.5) - 0.15
    lay(_soft(np.maximum(side, 0.40 - lean), 0.08) * 0.8, dark)
    lay(
        _soft(np.maximum(ear + 0.10, 0.22 - v), 0.05),
        np.array([0.62, 0.30, 0.27], dtype=np.float64),
    )
    lay(_soft(_oval(u, v, 0.0, -0.36, 0.34, 0.24)), pale)
    lay(_soft(_oval(u, v, 0.0, 0.02, 0.10, 0.40)), pale)
    for x in (-0.28, 0.28):
        lay(
            _soft(_oval(u, v, x, -0.04, 0.135, 0.12, -x)),
            np.array([0.45, 0.52, 0.22], dtype=np.float64),
        )
        lay(
            _soft(_oval(u, v, x, -0.04, 0.055, 0.11)),
            np.array([0.01, 0.01, 0.012], dtype=np.float64),
        )
    lay(_soft(_oval(u, v, 0.0, -0.24, 0.075, 0.05)), np.array([0.45, 0.13, 0.12], dtype=np.float64))
    mouth = np.abs(v + 0.36 + 0.10 * np.cos(lean * 14.0)) - 0.012
    lay(_soft(np.maximum(mouth, lean - 0.17), 0.03), dark)
    alpha = _soft(shape)
    for slope in (-0.10, 0.04, 0.18):
        hair = np.abs(v + 0.32 - slope * (lean - 0.3)) - 0.008
        hair = np.maximum(hair, np.maximum(0.32 - lean, lean - 0.95))
        whisker = _soft(hair, 0.022)
        lay(whisker, np.array([0.86, 0.84, 0.82], dtype=np.float64))
        alpha = np.maximum(alpha, whisker * 0.8)
    return color, np.asarray(alpha, dtype=np.float64)


def _mottle(shape: tuple[int, int], rng: np.random.Generator, scale: float) -> Field:
    y, x = np.meshgrid(
        np.linspace(0.0, 1.0, shape[0]), np.linspace(0.0, 1.0, shape[1]), indexing="ij"
    )
    field = np.zeros(shape, dtype=np.float64)
    for _ in range(14):
        k = rng.normal(size=2) * scale
        field += np.cos(6.283 * (k[0] * x + k[1] * y) + rng.uniform(0.0, 6.283))
    return np.asarray(field / 14.0**0.5, dtype=np.float64)


def fleece_print(height: int, width: int, metres: tuple[float, float], seed: int) -> Field:
    """Linear RGB print of ``metres`` (along, across) size, motifs 7 to 17 cm wide."""
    rng = np.random.default_rng(seed)
    canvas = np.asarray(
        ROSE * (1.0 + 0.07 * _mottle((height, width), rng, 4.0))[..., None], dtype=np.float64
    )
    dots = height / metres[0]
    placed: list[tuple[float, float, float]] = []
    painters: tuple[tuple[Painter, float, float], ...] = (
        (_face, 0.086, 0.55),
        (_paw, 0.046, 0.76),
        (_flower, 0.034, 0.86),
        (_leaf, 0.058, 1.0),
    )
    for _ in range(5200):
        roll = rng.random()
        paint, size = next((p, s) for p, s, limit in painters if roll <= limit)
        size *= rng.uniform(0.85, 1.15)
        y, x = rng.uniform(0.0, metres[0]), rng.uniform(0.0, metres[1])
        if any((y - q) ** 2 + (x - p) ** 2 < (0.96 * (size + s)) ** 2 for q, p, s in placed):
            continue
        placed.append((y, x, size))
        reach = int(size * 1.15 * dots) + 2
        top, left = int(y * dots), int(x * dots)
        rows = np.arange(max(top - reach, 0), min(top + reach, height), dtype=np.intp)
        cols = np.arange(max(left - reach, 0), min(left + reach, width), dtype=np.intp)
        if not len(rows) or not len(cols):
            continue
        b, a = np.meshgrid((rows - top) / dots / size, (cols - left) / dots / size, indexing="ij")
        # The rows run down the throw, so an upright face stands on its head in the array.
        turn = np.pi + rng.uniform(-0.5, 0.5) if paint is _face else rng.uniform(-3.1, 3.1)
        u = np.asarray(a * np.cos(turn) + b * np.sin(turn), dtype=np.float64)
        v = np.asarray(-a * np.sin(turn) + b * np.cos(turn), dtype=np.float64)
        color, alpha = paint(u, v, rng)
        r0, r1 = int(rows[0]), int(rows[-1]) + 1
        c0, c1 = int(cols[0]), int(cols[-1]) + 1
        patch = canvas[r0:r1, c0:c1]
        patch += (color - patch) * alpha[..., None]
    return np.asarray(np.clip(canvas, 0.0, 1.0), dtype=np.float64)
