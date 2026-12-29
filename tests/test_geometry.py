"""Check quantities independently of the viewer's sampled paths."""

from io import BytesIO, StringIO
from math import pi

import ezdxf
import pytest
from drawing import InvalidDrawing, read_drawing
from geometry import Unsupported, measure, poly_shape
from takeoff import calculate


def serialize(doc, binary=False):
    buffer = BytesIO() if binary else StringIO()
    doc.write(buffer, fmt="bin" if binary else "asc")
    return buffer.getvalue() if binary else buffer.getvalue().encode("utf-8")


def model(doc, mode="symbols", binary=False):
    return read_drawing(serialize(doc, binary), "test.dxf", mode)


def test_clockwise_and_counterclockwise_bulges():
    up = poly_shape([(0, 0, 0), (4, 0, 1), (4, 2, 0), (0, 2, 0)], True)
    down = poly_shape([(0, 0, 0), (0, 2, 0), (4, 2, -1), (4, 0, 0)], True)
    for shape in (up, down):
        assert shape.area == pytest.approx(8 + pi / 2, abs=1e-10)
        assert shape.length == pytest.approx(10 + pi, abs=1e-10)


def test_bulge_on_closing_edge_and_large_coordinates():
    base = 68500200
    data = [
        (base + 2, base + 1, 0),
        (base, base + 1, 0),
        (base, base - 1, 0),
        (base + 2, base - 1, 1),
    ]
    ring = poly_shape(data, True)
    assert ring.area == pytest.approx(4 + pi / 2)
    assert ring.length == pytest.approx(6 + pi)
    assert poly_shape(data, False).length == 6


def test_open_and_self_crossing_contours():
    invalid = [(0, 0), (3, 2), (0, 2), (2, 0)]
    with pytest.raises(Unsupported, match="crossing"):
        poly_shape(invalid, True)
    assert poly_shape(invalid, False).area is None
    with pytest.raises(Unsupported):
        poly_shape([(1, 1), (1, 1)], False)
    with pytest.raises(Unsupported):
        poly_shape([(1, 1), (float("inf"), 1)], False)


@pytest.mark.parametrize("style,area,length", [(0, 68, 72), (1, 64, 64), (2, 100, 40)])
def test_hatch_holes_and_nested_islands(style, area, length):
    h = ezdxf.new().modelspace().add_hatch()
    h.dxf.hatch_style = style
    for a, b in [(2, 8), (0, 10), (4, 6)]:
        h.paths.add_polyline_path([(a, a), (b, a), (b, b), (a, b)], is_closed=True)
    shape = measure(h)
    assert shape.area == area
    assert shape.length == length


def test_reject_crossing_hatch_paths():
    h = ezdxf.new().modelspace().add_hatch()
    for x in [0, 3]:
        h.paths.add_polyline_path([(x, 0), (x + 4, 0), (x + 4, 4), (x, 4)], is_closed=True)
    with pytest.raises(Unsupported, match="overlapping"):
        measure(h)


def test_circular_hatch_edges():
    h = ezdxf.new().modelspace().add_hatch()
    h.paths.add_edge_path().add_arc((0, 0), 2, 0, 360)
    assert measure(h).area == pytest.approx(4 * pi)
    e = h.paths.add_edge_path()
    e.add_line((-1, 0), (1, 0))
    e.add_arc((0, 0), 1, 0, 180)
    assert measure(h).area == pytest.approx(4 * pi - pi / 2)


@pytest.mark.parametrize("binary", [False, True])
def test_binary_ascii_legacy_polyline_and_unicode(binary):
    d = ezdxf.new("R2013", units=6)
    m = d.modelspace()
    m.add_polyline2d([(0, 0), (4, 0), (4, 3)], close=True, dxfattribs={"layer": "地板"})
    m.add_line((0, 0), (3, 4))
    m.add_text("演示")
    parsed = model(d, binary=binary)
    assert parsed["unit"] == "m"
    assert parsed["labels"][0]["text"] == "演示"
    assert parsed["groups"][0]["layer"] == "地板"
    assert calculate(parsed, {})["totals"] == dict(area=6, length=5, count=0)


def test_only_supported_planar_model_space_entities_are_measured():
    d = ezdxf.new(units=6)
    m = d.modelspace()
    m.add_line((0, 0, 5), (0, 3, 5))
    m.add_line((0, 0, 0), (0, 3, 1))
    m.add_polyline3d([(0, 0, 1), (1, 1, 1), (4, 2, 2)])
    m.add_circle((0, 0), 2, dxfattribs={"extrusion": (1, 0, 0)})
    m.add_ellipse((2, 3), (4, 0), 0.5)
    m.add_line((0, 0), (100, 0), dxfattribs={"layer": "REF-annotation"})
    d.layout().add_circle((0, 0), 4)
    parsed = model(d)
    assert calculate(parsed, {})["totals"] == dict(area=0, length=3, count=0)
    assert sum(issue["count"] for issue in parsed["issues"]) == 4


def test_open_polyline_does_not_silently_generate_area():
    d = ezdxf.new(units=6)
    d.modelspace().add_lwpolyline([(0, 0), (3, 0), (3, 4), (0, 0)])
    parsed = model(d)
    assert calculate(parsed, {})["totals"] == dict(area=0, length=12, count=0)
    assert "Open polyline" in parsed["issues"][0]["reason"]


def test_insert_array_mirroring_and_inherited_layer():
    d = ezdxf.new(units=6)
    block = d.blocks.new(name="A")
    block.add_lwpolyline([(0, 0), (2, 0), (2, 1), (0, 1)], close=True)
    ref = d.modelspace().add_blockref(
        "A", (10, 5), dxfattribs={"rotation": 90, "xscale": -2, "yscale": 2, "layer": "PADS"}
    )
    ref.grid((2, 3), (5, 7))
    symbols = model(d)
    assert calculate(symbols, {})["totals"] == dict(area=0, length=0, count=6)
    expanded = model(d, "geometry")
    assert expanded["groups"][0]["layer"] == "PADS"
    assert calculate(expanded, {})["totals"] == dict(area=48, length=0, count=0)
    assert len({f["handle"] for f in expanded["features"]}) == 6


def test_nested_block_counts_one_level_only():
    d = ezdxf.new(units=6)
    child = d.blocks.new("Item")
    child.add_line((0, 0), (3, 4))
    parent = d.blocks.new("Wrapper")
    parent.add_blockref("Item", (1, 1))
    parent.add_blockref("Item", (1, 2))
    d.modelspace().add_blockref("Wrapper", (0, 0))
    assert calculate(model(d), {})["totals"]["count"] == 1
    assert calculate(model(d, "unpack"), {})["totals"]["count"] == 2
    assert calculate(model(d, "geometry"), {})["totals"] == dict(area=0, length=10, count=0)


def test_missing_block_frozen_layer_and_references():
    d = ezdxf.new(units=6)
    d.layers.add("HIDDEN").freeze()
    m = d.modelspace()
    m.add_blockref("NOT_PRESENT", (0, 0))
    m.add_line((0, 0), (7, 0), dxfattribs={"layer": "HIDDEN"})
    m.add_line((0, 0), (4, 0), dxfattribs={"layer": "ref_fitout"})
    parsed = model(d)
    assert len(parsed["groups"]) == 1
    assert calculate(parsed, {})["used"] == 0
    assert calculate(parsed, {"rules": {"g1": {"enabled": True}}})["totals"]["length"] == 7
    assert any("missing block" in v["reason"] for v in parsed["issues"])


def test_block_grid_size_limit():
    d = ezdxf.new(units=6)
    block = d.blocks.new(name="B")
    block.add_line((0, 0), (1, 0))
    d.modelspace().add_blockref("B", (0, 0)).grid((200, 200), (3, 3))
    with pytest.raises(InvalidDrawing, match="array"):
        model(d)
