"""Build three synthetic fixtures. All plan dimensions below are in metres."""

import math
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment

OUT = Path(__file__).resolve().parents[1] / "samples"
OUT.mkdir(exist_ok=True)
ezdxf.options.write_fixed_meta_data_for_testing = True


def drawing(units=4):
    doc = ezdxf.new("R2013", units=units)
    doc.header["$INSUNITS"] = units
    doc.header["$LASTSAVEDBY"] = "Spantrace"
    for name, color in [
        ("Q-TIMBER", 4),
        ("Q-TILE", 5),
        ("Q-DECK", 6),
        ("Q-PARTITIONS", 7),
        ("Q-RAILING", 30),
        ("Q-DOORS", 2),
        ("Q-WINDOWS", 151),
        ("REF-WALL", 8),
        ("REF-FITOUT", 8),
        ("REF-TEXT", 7),
        ("REF-DIM", 9),
        ("REF-AXIS", 8),
    ]:
        doc.layers.add(name, color=color)
    return doc


def plan(wrapped=False):
    doc = drawing(0 if wrapped else 4)
    m = doc.blocks.new(name="LEVEL-01") if wrapped else doc.modelspace()
    door = doc.blocks.new(name="D-900")
    door.add_lwpolyline([(0, 0), (0, 900), (47, 900), (47, 0)], close=True)
    door.add_arc((0, 0), 900, 0, 90)
    door.add_line((0, 0), (900, 0))
    win = doc.blocks.new(name="W-1800")
    for y in [-70, 0, 70]:
        win.add_line((0, y), (1800, y))
    for x in [0, 900, 1800]:
        win.add_line((x, -95), (x, 95))

    def pt(x, y):
        return round(x * 1000, 5), round(y * 1000, 5)

    def rect(x, y, w, h, layer="REF-FITOUT"):
        m.add_lwpolyline(
            [pt(x, y), pt(x + w, y), pt(x + w, y + h), pt(x, y + h)],
            close=True,
            dxfattribs={"layer": layer},
        )

    def line(x, y, a, b, layer="REF-FITOUT"):
        m.add_line(pt(x, y), pt(a, b), dxfattribs={"layer": layer})

    def circle(x, y, r, layer="REF-FITOUT"):
        m.add_circle(pt(x, y), r * 1000, dxfattribs={"layer": layer})

    def label(x, y, s, h=190, layer="REF-TEXT", angle=0):
        m.add_text(s, dxfattribs={"layer": layer, "height": h, "rotation": angle}).set_placement(
            pt(x, y), align=TextEntityAlignment.MIDDLE_CENTER
        )

    def insert(name, x, y, angle, layer, mirror=1):
        m.add_blockref(
            name, pt(x, y), dxfattribs={"layer": layer, "rotation": angle, "yscale": mirror}
        )

    rooms = [
        ("LOUNGE", 0, 0, 6, 6, "TIMBER", 3.85, 4.9),
        ("KITCHEN", 0, 6, 6, 4, "TILE", 2.67, 6.58),
        ("ENTRY", 6, 0, 5, 4, "TIMBER", 8.15, 2.54),
        ("STUDIO", 6, 4, 5, 6, "TIMBER", 8.55, 6.15),
        ("GUEST", 11, 0, 5, 4, "TIMBER", 13.0, 3.26),
        ("BATH", 11, 4, 2.5, 2.6, "TILE", 12.61, 4.88),
        ("UTILITY", 13.5, 4, 2.5, 2.6, "TILE", 14.83, 5.43),
        ("BEDROOM", 11, 6.6, 5, 3.4, "TIMBER", 13.24, 7.25),
        ("DECK", -2.4, 0, 2.4, 6, "DECK", -1.2, 3.1),
    ]
    for name, x, y, w, h, layer, tx, ty in rooms:
        rect(x, y, w, h, "Q-" + layer)
        label(tx, ty, name, 183 if len(name) < 7 else 168)
        label(tx, ty - 0.345, f"{w * h:.1f} m²", 142)
    # The faint walls are for orientation only. The takeoff uses trimmed centre lines.
    for offset in (-0.12, 0.12):
        rect(0 + offset, 0 + offset, 16 - 2 * offset, 10 - 2 * offset, "REF-WALL")
    for x, y, a, b in [
        (6, 0, 6, 1.55),
        (6, 2.45, 6, 10),
        (11, 0, 11, 2),
        (11, 2.9, 11, 4.65),
        (11, 5.55, 11, 7.5),
        (11, 8.4, 11, 10),
        (6, 4, 7.2, 4),
        (8.1, 4, 14.1, 4),
        (15, 4, 16, 4),
        (11, 6.6, 16, 6.6),
        (13.5, 4, 13.5, 6.6),
    ]:
        line(x, y, a, b, "Q-PARTITIONS")
        if x == a:
            rect(x - 0.07, y, 0.14, b - y, "REF-WALL")
        else:
            rect(x, y - 0.07, a - x, 0.14, "REF-WALL")
    for x, y, angle, flip in [
        (6, 1.55, 90, 1),
        (11, 2, 90, -1),
        (11, 4.65, 90, -1),
        (11, 7.5, 90, -1),
        (7.2, 4, 0, 1),
        (14.1, 4, 0, 1),
        (7.7, 0, 0, 1),
    ]:
        insert("D-900", x, y, angle, "Q-DOORS", flip)
    for x, y, angle in [
        (1.2, 10, 0),
        (7, 10, 0),
        (12.6, 10, 0),
        (1.2, 0, 0),
        (4, 0, 0),
        (12.5, 0, 0),
        (0, 7.4, 90),
        (16, 0.9, 90),
        (16, 4.4, 90),
        (16, 7.4, 90),
    ]:
        insert("W-1800", x, y, angle, "Q-WINDOWS")
    m.add_lwpolyline(
        [pt(0, 0), pt(-2.4, 0), pt(-2.4, 6), pt(0, 6)], dxfattribs={"layer": "Q-RAILING"}
    )
    for i in range(1, 12):
        x = -2.4 + i * 0.2
        if 3 <= i <= 9:
            line(x, 0.08, x, 2.49)
            line(x, 3.37, x, 5.92)
        else:
            line(x, 0.08, x, 5.92)
    for x, y in [(-1.25, 1.35), (-1.25, 4.93)]:
        circle(x, y, 0.46)
        for a in range(0, 360, 120):
            circle(x + 0.69 * math.cos(math.radians(a)), y + 0.69 * math.sin(math.radians(a)), 0.18)
    # Kitchen bench, sink, hob and island.
    rect(0.2, 9.18, 5.62, 0.61)
    for k in range(1, 9):
        line(0.2 + 0.625 * k, 9.18, 0.2 + 0.625 * k, 9.79)
    rect(1.62, 9.25, 0.92, 0.47)
    for k in (4.12, 4.48):
        for j in (9.35, 9.61):
            circle(k, j, 0.095)
    rect(1.2, 7.56, 3.5, 0.83)
    for k in range(4):
        circle(1.7 + 0.8 * k, 7.17, 0.18)
    # Lounge, dining area and stairs.
    rect(0.48, 1.55, 0.89, 3.1)
    rect(0.51, 1.57, 0.22, 3.04)
    for i in range(3):
        rect(0.76, 1.64 + i * 0.98, 0.54, 0.92)
    rect(2.12, 2.27, 1.04, 1.6)
    rect(4.96, 2.74, 0.4, 1.75)
    rect(2.05, 0.46, 2.32, 1.02)
    for x in (2.44, 3.23, 4.02):
        for y in (0.25, 1.7):
            rect(x - 0.19, y - 0.155, 0.38, 0.31)
    rect(9.19, 0.23, 1.43, 3.48)
    for k in range(1, 13):
        line(9.19, 0.23 + k * 0.2677, 10.62, 0.23 + k * 0.2677)
    line(9.91, 0.54, 9.91, 3.45)
    line(9.75, 3.2, 9.91, 3.45)
    line(10.07, 3.2, 9.91, 3.45)
    # Drafting desks and bookshelves.
    for x in (6.56, 8.74):
        rect(x, 8.1, 1.72, 0.84)
        rect(x + 0.49, 8.51, 0.73, 0.28)
        circle(x + 0.84, 7.65, 0.28)
    rect(6.22, 5.2, 0.42, 4.52)
    for i in range(1, 7):
        line(6.22, 5.2 + i * 0.645, 6.64, 5.2 + i * 0.645)
    # Bedroom and guest furniture.
    for x, y in [(13.63, 7.56), (13.63, 0.84)]:
        rect(x, y, 2.11, 1.82)
        rect(x + 0.12, y + 0.1, 1.26, 1.62)
        for dy in (0.17, 0.99):
            rect(x + 1.5, y + dy, 0.42, 0.68)
        for dy in (-0.49, 1.89):
            rect(x + 1.61, y + dy, 0.47, 0.42)
    rect(11.32, 0.26, 0.51, 1.42)
    rect(11.32, 9.23, 1.28, 0.54)
    rect(11.24, 5.75, 1.03, 0.55)
    circle(11.77, 6.02, 0.17)
    rect(12.47, 5.35, 0.78, 1)
    line(12.47, 5.35, 13.25, 6.35)
    line(12.47, 6.35, 13.25, 5.35)
    for x in (13.89, 14.55, 15.21):
        rect(x, 5.77, 0.63, 0.58)
        circle(x + 0.32, 6.04, 0.19)
    # Thin witness lines, ticks, axis bubbles and dimension strings are reference layers.
    for xx, cap in zip([0, 6, 11, 16], "ABCD"):
        line(xx, 10.15, xx, 11.32, "REF-DIM")
        line(xx - 0.1, 10.54, xx + 0.1, 10.76, "REF-DIM")
        circle(xx, 11.57, 0.24, "REF-AXIS")
        label(xx, 11.57, cap, 175, "REF-DIM")
    line(-0.28, 10.65, 16.28, 10.65, "REF-DIM")
    for x, s in [(3, "6 000"), (8.5, "5 000"), (13.5, "5 000")]:
        label(x, 10.9, s, 165, "REF-DIM")
    for i, yy in enumerate([0, 4, 6.6, 10]):
        line(16.14, yy, 17.32, yy, "REF-DIM")
        line(16.54, yy - 0.1, 16.76, yy + 0.1, "REF-DIM")
        circle(17.57, yy, 0.24, "REF-AXIS")
        label(17.57, yy, str(i + 1), 175, "REF-DIM")
    line(16.65, -0.28, 16.65, 10.28, "REF-DIM")
    for y, s in [(2, "4 000"), (5.3, "2 600"), (8.3, "3 400")]:
        label(16.94, y, s, 165, "REF-DIM", 90)
    line(-2.4, -0.75, 16, -0.75, "REF-DIM")
    for x in (-2.4, 0, 16):
        line(x, -0.13, x, -0.93, "REF-DIM")
        line(x - 0.11, -0.86, x + 0.11, -0.64, "REF-DIM")
    label(-1.2, -0.49, "2 400", 165, "REF-DIM")
    label(8, -0.49, "16 000", 165, "REF-DIM")
    # North pointer.
    circle(-1.32, 9.1, 0.71, "REF-AXIS")
    line(-1.32, 8.37, -1.32, 9.94, "REF-AXIS")
    line(-1.7, 8.8, -1.32, 9.86, "REF-AXIS")
    line(-0.94, 8.8, -1.32, 9.86, "REF-AXIS")
    line(-1.7, 8.8, -1.32, 9.04, "REF-AXIS")
    line(-0.94, 8.8, -1.32, 9.04, "REF-AXIS")
    label(-1.32, 10.25, "N", 220, "REF-DIM")
    if wrapped:
        doc.modelspace().add_blockref("LEVEL-01", (1000, 1000))
    doc.set_modelspace_vport(15500, (7700, 5500))
    doc.saveas(OUT / ("03-wrapped-unitless.dxf" if wrapped else "01-alder-house.dxf"))


def curved():
    doc = drawing(6)
    m = doc.modelspace()
    # 8 x 6 courtyard with a 2 x 2 void. The hatch starts disabled for takeoff.
    hatch = m.add_hatch(dxfattribs={"layer": "Q-TILE"})
    hatch.paths.add_polyline_path([(0, 0), (8, 0), (8, 6), (0, 6)], is_closed=True, flags=1)
    hatch.paths.add_polyline_path([(3, 2), (5, 2), (5, 4), (3, 4)], is_closed=True, flags=0)
    m.add_lwpolyline([(0, 0), (8, 0), (8, 6), (0, 6)], close=True, dxfattribs={"layer": "REF-WALL"})
    m.add_lwpolyline([(3, 2), (5, 2), (5, 4), (3, 4)], close=True, dxfattribs={"layer": "REF-WALL"})
    # Rectangle 4 x 2 plus a semicircular end with radius one.
    m.add_lwpolyline(
        [(10, 1, 0), (14, 1, 1), (14, 3, 0), (10, 3, 0)],
        format="xyb",
        close=True,
        dxfattribs={"layer": "Q-DECK"},
    )
    m.add_circle((11, 5), 0.75, dxfattribs={"layer": "Q-TIMBER"})
    m.add_arc((14, 5), 1, 0, 180, dxfattribs={"layer": "Q-RAILING"})
    doc.set_modelspace_vport(11, (7.5, 3))
    doc.saveas(OUT / "02-curved-courtyard.dxf")


if __name__ == "__main__":
    plan()
    curved()
    plan(wrapped=True)
