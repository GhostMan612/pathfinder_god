# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Fog of war — polygon-mask fog with holes, boolean cut/subtract reveal.

Clean-room reimplementation of the *technique* described in REA pass-1
report §5.3 (``~/workspace/your_files/pathfinder-god-rea-pass-1-2026-12-07.md``):
fog is a polygon mask with holes; revealing an area is a boolean
``difference`` of the cut shape against each fog polygon, and keeping only
an area is a boolean ``intersection``. No Owlbear legacy 1.0 code (no
LICENSE; non-profit/non-commercial/private-use only) and no GPL-3.0
dynamic-fog extension code was read or copied — only the behavioral
description in the pass-1 report.

Vocabulary adapted from the Owlbear Rodeo SDK (MIT, LICENSE
"Copyright (c) Owlbear Rodeo"): the fog-settings surface — ``color``,
``strokeWidth``, ``filled`` — as field names only. The MIT license text
for that vocabulary follows:

    MIT License

    Copyright (c) Owlbear Rodeo

    Permission is hereby granted, free of charge, to any person obtaining a
    copy of this software and associated documentation files (the
    "Software"), to deal in the Software without restriction, including
    without limitation the rights to use, copy, modify, merge, publish,
    distribute, sublicense, and/or sell copies of the Software, and to
    permit persons to whom the Software is furnished to do so, subject to
    the following conditions:

    The above copyright notice and this permission notice shall be included
    in all copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
    EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
    MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
    IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
    CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,
    TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
    SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

Boolean geometry is done by Shapely (BSD-3-Clause) as a dependency —
never hand-rolled here. Pure functions only: no LLM, no randomness, no
unseeded anything. All coordinates are grid coordinates (floats); a
polygon point is ``(x, y)`` with ``x`` right and ``y`` down, matching
``MapGrid``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from shapely.geometry import MultiPolygon, Point, Polygon

Point2D = tuple[float, float]


@dataclass
class FogPolygon:
    """One fog region: an outer ring plus zero or more holes.

    Points are grid coordinates. The ring need not repeat its first point
    at the end; a repeated closing point is dropped on validation.
    """

    points: list[Point2D] = field(default_factory=list)
    holes: list[list[Point2D]] = field(default_factory=list)


@dataclass
class FogMask:
    """The whole fog layer: polygons plus the MIT-SDK settings surface."""

    polygons: list[FogPolygon] = field(default_factory=list)
    color: str = "#0a0d14"
    stroke_width: float = 1.0
    filled: bool = True


def _coerce_point(raw: object) -> Point2D:
    try:
        x, y = raw  # type: ignore[misc]
    except (TypeError, ValueError):
        raise ValueError(f"polygon point must be an (x, y) pair, got {raw!r}") from None
    try:
        fx, fy = float(x), float(y)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise ValueError(f"polygon point coordinates must be numbers, got {raw!r}") from None
    if not (math.isfinite(fx) and math.isfinite(fy)):
        raise ValueError(f"polygon point coordinates must be finite, got {raw!r}")
    return (fx, fy)


def validate_polygon(
    points: Sequence[object],
    *,
    width: float | None = None,
    height: float | None = None,
) -> list[Point2D]:
    """Validate one ring and return its normalized points.

    Rules: at least 3 distinct points; all coordinates finite numbers;
    inside ``0 <= x <= width`` / ``0 <= y <= height`` when bounds are
    given; the ring must form a valid (non-self-intersecting) polygon.
    A repeated closing point is dropped. Raises ``ValueError`` loudly.
    """
    if not isinstance(points, (list, tuple)):
        # ValueError is the module contract: every invalid input is a
        # ValueError so the API maps it to a 400 uniformly.
        raise ValueError(f"polygon points must be a list, got {type(points).__name__}")  # noqa: TRY004
    coerced = [_coerce_point(p) for p in points]
    if coerced and coerced[0] == coerced[-1]:
        coerced = coerced[:-1]
    if len(set(coerced)) < 3:
        raise ValueError(
            f"polygon needs at least 3 distinct points, got {len(set(coerced))}"
        )
    if width is not None:
        if width <= 0:
            raise ValueError(f"width must be positive, got {width!r}")
        if any(x < 0 or x > width for x, _ in coerced):
            raise ValueError(f"polygon points must satisfy 0 <= x <= {width}")
    if height is not None:
        if height <= 0:
            raise ValueError(f"height must be positive, got {height!r}")
        if any(y < 0 or y > height for _, y in coerced):
            raise ValueError(f"polygon points must satisfy 0 <= y <= {height}")
    shape = Polygon(coerced)
    if not shape.is_valid:
        raise ValueError("polygon is not valid (self-intersecting or degenerate)")
    if shape.area <= 0:
        raise ValueError("polygon must enclose a non-zero area")
    return coerced


def validate_fog_polygon(
    polygon: FogPolygon,
    *,
    width: float | None = None,
    height: float | None = None,
) -> FogPolygon:
    """Validate a polygon and its holes; returns a normalized copy."""
    outer = validate_polygon(polygon.points, width=width, height=height)
    holes: list[list[Point2D]] = []
    for hole in polygon.holes:
        holes.append(validate_polygon(hole, width=width, height=height))
    shape = Polygon(outer, holes=holes)
    if not shape.is_valid:
        raise ValueError("polygon with holes is not valid")
    return FogPolygon(points=outer, holes=holes)


def _to_shapely(polygon: FogPolygon) -> Polygon:
    return Polygon(polygon.points, holes=polygon.holes or None)


def _from_shapely(geom: object) -> list[FogPolygon]:
    """Split a Shapely result into FogPolygons; drops empty/degenerate parts."""
    parts: list[Polygon] = []
    if isinstance(geom, Polygon):
        parts = [geom]
    elif isinstance(geom, MultiPolygon):
        parts = list(geom.geoms)
    out: list[FogPolygon] = []
    for part in parts:
        if part.is_empty or part.area <= 0:
            continue
        exterior = [(float(x), float(y)) for x, y in part.exterior.coords[:-1]]
        holes = [
            [(float(x), float(y)) for x, y in ring.coords[:-1]]
            for ring in part.interiors
        ]
        if len(set(exterior)) < 3:
            continue
        out.append(FogPolygon(points=exterior, holes=holes))
    return out


def full_map_fog(width: int, height: int) -> FogMask:
    """Whole-map fog: one rectangle covering the full grid.

    This preserves today's default coverage — ``derive_scene`` used to
    emit a density-only ``MapFog`` over the whole map when rooms exist;
    the same coverage is now expressed as geometry.
    """
    if not isinstance(width, int) or not isinstance(height, int):
        # ValueError is the module contract (see above).
        raise ValueError(f"map size must be ints, got {width!r} x {height!r}")  # noqa: TRY004
    if width < 1 or height < 1:
        raise ValueError(f"map size must be positive, got {width} x {height}")
    rect = FogPolygon(
        points=[(0.0, 0.0), (float(width), 0.0), (float(width), float(height)), (0.0, float(height))]
    )
    return FogMask(polygons=[rect])


def cut(fog: FogMask, shape: FogPolygon) -> FogMask:
    """Difference the cut shape out of the fog (reveal).

    A cut fully inside a fog polygon becomes a hole in that polygon; a
    cut overlapping an edge trims the polygon; a cut covering a polygon
    removes it. The fog settings (color/stroke/filled) are preserved.
    """
    cut_shape = validate_fog_polygon(shape)
    cutter = _to_shapely(cut_shape)
    revealed: list[FogPolygon] = []
    for polygon in fog.polygons:
        base = _to_shapely(validate_fog_polygon(polygon))
        revealed.extend(_from_shapely(base.difference(cutter)))
    return FogMask(
        polygons=revealed,
        color=fog.color,
        stroke_width=fog.stroke_width,
        filled=fog.filled,
    )


def intersect(fog: FogMask, shape: FogPolygon) -> FogMask:
    """Keep only the part of the fog that overlaps the shape."""
    keep_shape = validate_fog_polygon(shape)
    keeper = _to_shapely(keep_shape)
    kept: list[FogPolygon] = []
    for polygon in fog.polygons:
        base = _to_shapely(validate_fog_polygon(polygon))
        kept.extend(_from_shapely(base.intersection(keeper)))
    return FogMask(
        polygons=kept,
        color=fog.color,
        stroke_width=fog.stroke_width,
        filled=fog.filled,
    )


def point_visible(fog: FogMask, x: float, y: float) -> bool:
    """True when the grid point is NOT under fog.

    A point inside a hole counts as visible: Shapely holes are excluded
    from the polygon's coverage, so a revealed area stays revealed.
    """
    try:
        px, py = float(x), float(y)
    except (TypeError, ValueError):
        raise ValueError(f"point coordinates must be numbers, got ({x!r}, {y!r})") from None
    if not (math.isfinite(px) and math.isfinite(py)):
        raise ValueError("point coordinates must be finite")
    point = Point(px, py)
    for polygon in fog.polygons:
        if _to_shapely(validate_fog_polygon(polygon)).covers(point):
            return False
    return True
