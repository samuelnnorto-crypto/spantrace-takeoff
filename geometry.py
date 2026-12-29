"""Analytical XY takeoff. Only the on-screen paths and ring topology use sampled arcs."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ezdxf.entities.boundary_paths import ArcEdge, EdgePath, LineEdge, PolylinePath
from shapely.geometry import Polygon

TAU = 2 * math.pi
MAX_PATH_POINTS = 30000


class Unsupported(ValueError):
    """A shape that requires a takeoff decision outside the implemented scope."""


@dataclass
class Shape:
    paths: list
    length: float
    area: float | None = None


def xy(point):
    x, y = float(point[0]), float(point[1])
    if not all(math.isfinite(v) and abs(v) < 1e12 for v in (x, y)):
        raise Unsupported("Bad coordinates")
    return (x, y)


def xy_plane(entity):
    n = entity.dxf.get("extrusion", (0, 0, 1))
    if abs(n[0]) > 1e-9 or abs(n[1]) > 1e-9 or not math.isclose(abs(n[2]), 1.0, abs_tol=1e-9):
        raise Unsupported("Tilted extrusion")
    return -1 if n[2] < 0 else 1


def arc_path(center, radius, begin, theta):
    if not (1e-10 < radius < 1e12 and math.isfinite(begin) and math.isfinite(theta)):
        raise Unsupported("Invalid radius or angle")
    cx, cy = xy(center)
    steps = max(2, math.ceil(abs(theta) / (math.pi / 40)))
    return [
        (
            cx + radius * math.cos(begin + theta * i / steps),
            cy + radius * math.sin(begin + theta * i / steps),
        )
        for i in range(steps + 1)
    ]


def poly_shape(vertices, closed):
    """Each (x,y,bulge) vertex owns the outgoing segment, including the closing edge."""
    if len(vertices) < 2 or len(vertices) > MAX_PATH_POINTS:
        raise Unsupported("Vertex count out of range")
    ox, oy = xy(vertices[0])
    path = [(ox, oy)]
    signed = length = 0.0
    for i in range(len(vertices) if closed else len(vertices) - 1):
        a, b = vertices[i], vertices[(i + 1) % len(vertices)]
        x, y = xy(a)
        u, v = xy(b)
        chord = math.hypot(u - x, v - y)
        if chord < 1e-12:
            continue
        bulge = float(a[2] if len(a) > 2 else 0)
        if not math.isfinite(bulge) or abs(bulge) > 1e7:
            raise Unsupported("Invalid bulge")
        signed += ((x - ox) * (v - oy) - (y - oy) * (u - ox)) / 2
        if abs(bulge) > 1e-9:
            sweep = 4 * math.atan(bulge)
            radius = chord * (1 + bulge * bulge) / (4 * abs(bulge))
            shift = (1 - bulge * bulge) / (4 * bulge)
            center = ((x + u) / 2 - (v - y) * shift, (y + v) / 2 + (u - x) * shift)
            begin = math.atan2(y - center[1], x - center[0])
            path.extend(arc_path(center, radius, begin, sweep)[1:-1])
            length += abs(sweep) * radius
            # Circular segment contribution, signed for clockwise bulges.
            term = (
                (sweep - math.sin(sweep)) if abs(sweep) > 0.001 else sweep**3 / 6 - sweep**5 / 120
            )
            signed += radius * radius * term / 2
        else:
            length += chord
        path.append((u, v))
        if len(path) > MAX_PATH_POINTS:
            raise Unsupported("Preview path too large")
    if length < 1e-10:
        raise Unsupported("Zero length")
    if closed:
        if len(path) < 4 or abs(signed) < 1e-12 or not Polygon(path).is_valid:
            raise Unsupported("Invalid or self-crossing ring")
        return Shape([path], length, abs(signed))
    return Shape([path], length)


def hatch_ring(boundary):
    if isinstance(boundary, PolylinePath):
        if (
            not boundary.is_closed
            and math.dist(xy(boundary.vertices[0]), xy(boundary.vertices[-1])) > 1e-7
        ):
            raise Unsupported("Open hatch boundary")
        return poly_shape(boundary.vertices, True)
    if not isinstance(boundary, EdgePath):
        raise Unsupported("Unsupported hatch edge")
    vertices = []
    last = None
    for edge in boundary.edges:
        if not isinstance(edge, (ArcEdge, LineEdge)):
            raise Unsupported("Hatch spline or ellipse")
        start, end = xy(edge.real_start_point), xy(edge.real_end_point)
        if last is not None and math.dist(last, start) > 1e-6:
            raise Unsupported("Disjoint hatch loop")
        bulge = 0
        if isinstance(edge, ArcEdge):
            delta = math.radians((edge.end_angle - edge.start_angle) % 360 or 360)
            if delta >= TAU - 1e-10:
                if len(boundary.edges) != 1:
                    raise Unsupported("Disconnected circular hatch")
                r = edge.radius
                points = arc_path(edge.center, r, 0, TAU)
                points[-1] = points[0]
                return Shape([points], TAU * r, math.pi * r * r)
            bulge = math.tan(delta / 4) * (1 if edge.ccw else -1)
        vertices.append((*start, bulge))
        last = end
    if not vertices or math.dist(last, xy(vertices[0])) > 1e-6:
        raise Unsupported("Open hatch loop")
    return poly_shape(vertices, True)


def hatch_shape(entity):
    if not 0 < len(entity.paths) <= 96:
        raise Unsupported("Hatch boundary count out of range")
    rings = [hatch_ring(path) for path in entity.paths]
    if sum(len(sh.paths[0]) for sh in rings) > MAX_PATH_POINTS:
        raise Unsupported("Hatch preview too large")
    # Detect islands by containment, not winding direction or creation order.
    polygons = [Polygon(r.paths[0]) for r in rings]
    style = entity.dxf.get("hatch_style", 0)
    paths = []
    length = area = 0
    for i, ring in enumerate(polygons):
        depth = 0
        for j, other in enumerate(polygons):
            if j == i:
                continue
            if other.boundary.intersects(ring.boundary):
                raise Unsupported("Touching or overlapping hatch rings")
            if other.contains(ring):
                depth += 1
        if style == 2 and depth > 0 or style == 1 and depth > 1:
            continue
        paths.extend(rings[i].paths)
        area += (-1 if depth % 2 else 1) * rings[i].area
        length += rings[i].length
    if area <= 0:
        raise Unsupported("Empty hatch")
    return Shape(paths, length, area)


def measure(entity):
    kind = entity.dxftype()
    dxf = entity.dxf
    if kind == "LINE":
        a, b = dxf.start, dxf.end
        if abs(a.z - b.z) > 1e-7:
            raise Unsupported("Non-planar line")
        points = [xy(a), xy(b)]
        length = math.dist(*points)
        if length < 1e-10:
            raise Unsupported("Zero length")
        return Shape([points], length)
    if kind not in {"LWPOLYLINE", "POLYLINE", "CIRCLE", "ARC", "HATCH"}:
        raise Unsupported("Unsupported " + kind)
    orientation = xy_plane(entity)
    if kind == "LWPOLYLINE":
        shape = poly_shape(entity.get_points("xyb"), bool(entity.closed))
    elif kind == "POLYLINE":
        if not entity.is_2d_polyline or dxf.flags & 6:
            raise Unsupported("3D or fitted polyline")
        vertices = [(*xy(v.dxf.location), v.dxf.get("bulge", 0)) for v in entity.vertices]
        shape = poly_shape(vertices, bool(entity.is_closed))
    elif kind == "HATCH":
        shape = hatch_shape(entity)
    else:
        radius = float(dxf.radius)
        full = kind == "CIRCLE"
        start = 0 if full else math.radians(dxf.start_angle)
        span = TAU if full else math.radians((dxf.end_angle - dxf.start_angle) % 360 or 360)
        coords = arc_path(dxf.center, radius, start, span)
        if full:
            coords[-1] = coords[0]
        shape = Shape([coords], radius * span, math.pi * radius**2 if full else None)
    if orientation < 0:
        shape.paths = [[(-x, y) for x, y in path] for path in shape.paths]
    if not math.isfinite(shape.length) or (
        shape.area is not None and not math.isfinite(shape.area)
    ):
        raise Unsupported("Non-finite measure")
    return shape
