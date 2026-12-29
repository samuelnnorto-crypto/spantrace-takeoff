"""DXF model-space reader. Xrefs are never opened. No external tools are used."""

from __future__ import annotations

import math
import re
from collections import Counter
from io import BytesIO, TextIOWrapper

import ezdxf
from ezdxf.document import Drawing
from ezdxf.lldxf.const import DXFError
from ezdxf.lldxf.tagger import binary_tags_loader
from ezdxf.lldxf.validator import binary_dxf_info, dxf_info
from geometry import Unsupported, measure, xy

MAX_BYTES = 12 * 1024 * 1024
MAX_VISITS = 25000
MAX_POINTS = 260000
MAX_GROUPS = 500
MODES = ("symbols", "unpack", "geometry")
UNIT_CODES = {
    1: "in",
    2: "ft",
    3: "mi",
    4: "mm",
    5: "cm",
    6: "m",
    7: "km",
    10: "yd",
    14: "dm",
    21: "usft",
}
FACTORS = {
    "mm": 0.001,
    "cm": 0.01,
    "dm": 0.1,
    "m": 1,
    "km": 1000,
    "in": 0.0254,
    "ft": 0.3048,
    "yd": 0.9144,
    "mi": 1609.344,
    "usft": 1200 / 3937,
}
COLORS = {
    "area": ["#54daca", "#839dff", "#bd93f9", "#7dc8ed", "#85dda5", "#d0e07c"],
    "length": ["#e5edf6", "#f3b666", "#fc9a89", "#83bfed"],
    "block": ["#ffbc61", "#65beff", "#ef8eb4", "#77d2b6"],
    "hatch": ["#7f9eec", "#91dfa7", "#6eced8"],
}
STYLES = {
    "Q-TIMBER": "#52dbc6",
    "Q-TILE": "#88a6ff",
    "Q-DECK": "#b896f5",
    "Q-PARTITIONS": "#eff5fd",
    "Q-RAILING": "#f69486",
    "Q-DOORS": "#ffbd62",
    "Q-WINDOWS": "#63c5ff",
}


class InvalidDrawing(ValueError):
    pass


def load_dxf(raw):
    if not raw or len(raw) > MAX_BYTES:
        raise InvalidDrawing("Use a non-empty DXF file up to 12 MB.")
    if raw[:4] in {b"AC10", b"AC1."}:
        raise InvalidDrawing(
            "This is a DWG. Export a DXF from CAD or use the optional Windows converter."
        )
    try:
        if raw.startswith(b"AutoCAD Binary DXF"):
            info = binary_dxf_info(raw)
            doc = Drawing.load(binary_tags_loader(raw, errors="replace"))
        else:
            raw = raw.removeprefix(b"\xef\xbb\xbf")
            if b"SECTION" not in raw[:4096].upper() or b"EOF" not in raw[-1024:].upper():
                raise InvalidDrawing(
                    "This is not a complete DXF. Export model space to an ASCII DXF."
                )
            info = dxf_info(TextIOWrapper(BytesIO(raw), encoding="latin1"))
            encoding = "utf-8" if info.version >= "AC1021" else info.encoding
            doc = ezdxf.read(TextIOWrapper(BytesIO(raw), encoding=encoding, errors="replace"))
    except InvalidDrawing:
        raise
    except (
        DXFError,
        ValueError,
        TypeError,
        IndexError,
        OverflowError,
        KeyError,
        AttributeError,
        UnicodeError,
        StopIteration,
        ZeroDivisionError,
        AssertionError,
        RecursionError,
    ) as exc:
        raise InvalidDrawing(
            "DXF parsing failed. Audit the file in CAD and save a fresh DXF."
        ) from exc
    code = int(info.insert_units or 0)
    return doc, code, info.version


def safe_label(v):
    return re.sub(r"[\x00-\x1f]+", " ", str(v)).strip()[:180]


def ref_layer(name):
    return name.upper().startswith(("REF-", "REF_", "DEFPOINTS", "XREF-"))


def read_drawing(raw, filename, mode="symbols"):
    if mode not in MODES:
        raise InvalidDrawing("Unknown block handling mode.")
    doc, code, version = load_dxf(raw)
    groups = {}
    features = []
    annotations = []
    issues = Counter()
    counts = Counter()
    layer_count = len(doc.layers)
    invisible = {
        layer.dxf.name.casefold() for layer in doc.layers if layer.is_off() or layer.is_frozen()
    }
    extents = [math.inf, math.inf, -math.inf, -math.inf]
    points = 0
    visits = 0

    def account(paths):
        nonlocal points
        for path in paths:
            points += len(path)
            if points > MAX_POINTS:
                raise InvalidDrawing(
                    "Too much geometry for one preview. Export a smaller selection."
                )
            for p in path:
                x, y = xy(p)
                extents[0] = min(extents[0], x)
                extents[1] = min(extents[1], y)
                extents[2] = max(extents[2], x)
                extents[3] = max(extents[3], y)

    def visit():
        nonlocal visits
        visits += 1
        if visits > MAX_VISITS:
            raise InvalidDrawing(
                "More than 25,000 objects after block expansion. Export a smaller selection."
            )

    def group_for(layer, kind, block):
        key = (layer, kind, block)
        if key not in groups:
            if len(groups) >= MAX_GROUPS:
                raise InvalidDrawing("More than 500 measurement groups. Export selected layers.")
            palette = COLORS[kind]
            color = STYLES.get(layer.upper(), palette[counts[kind] % len(palette)])
            counts[kind] += 1
            hidden = layer.casefold() in invisible
            groups[key] = dict(
                id="g" + str(len(groups) + 1),
                layer=layer,
                kind=kind,
                block=block,
                color=color,
                default=not hidden and kind != "hatch",
                hidden=hidden,
            )
        return groups[key]["id"]

    def warn(reason):
        issues[safe_label(reason)] += 1

    def add(layer, source, identifier, kind, paths, length=0, area=None, block="", label=None):
        account(paths)
        reference = ref_layer(layer) or kind == "text"
        gid = None if reference else group_for(layer, kind, block)
        feature = dict(
            id=len(features),
            group=gid,
            layer=layer,
            entity=source,
            handle=identifier,
            kind=kind,
            length=length,
            area=area,
            paths=paths,
            block=block,
        )
        if label:
            feature["label"] = label
        features.append(feature)

    def copies(e):
        size = e.dxf.get("row_count", 1) * e.dxf.get("column_count", 1)
        if size < 1 or size > MAX_VISITS:
            raise InvalidDrawing("Block array exceeds the import limit.")
        return e.multi_insert() if size > 1 else (e,)

    def children(e):
        def skipped(obj, reason):
            warn("Transformation skipped " + obj.dxftype())

        yield from e.virtual_entities(skipped_entity_callback=skipped)

    def block_ok(e, parents):
        name = e.dxf.name
        if name.casefold() in parents or len(parents) >= 10:
            warn("Recursive or deeply nested block")
            return False
        layout = e.block()
        if layout is None or layout.block.is_xref or layout.block.is_xref_overlay:
            warn("External or missing block")
            return False
        return True

    def graphics(e, parents):
        """Expand symbol geometry only for display. Never charge the same lines twice."""
        if not block_ok(e, parents):
            return []
        artwork = []
        n = 0
        branch = parents + (e.dxf.name.casefold(),)
        for child in children(e):
            visit()
            try:
                if child.dxftype() == "INSERT":
                    for sub in copies(child):
                        visit()
                        paths = graphics(sub, branch)
                        n += sum(len(p) for p in paths)
                        artwork.extend(paths)
                elif child.dxftype() not in {"TEXT", "MTEXT", "ATTRIB", "ATTDEF", "HATCH"}:
                    paths = measure(child).paths
                    n += sum(len(p) for p in paths)
                    artwork.extend(paths)
                if n > MAX_POINTS:
                    raise InvalidDrawing("A single symbol has too many vertices.")
            except Unsupported as ex:
                warn("Symbol preview · " + str(ex))
        return artwork

    def walk(e, source, parent="0", parents=()):
        visit()
        kind = e.dxftype()
        layer = safe_label(e.dxf.get("layer", "0"))
        if layer == "0":
            layer = parent
        if kind == "INSERT":
            if not block_ok(e, parents):
                return
            name = safe_label(e.dxf.name)
            branch = parents + (e.dxf.name.casefold(),)
            for idx, insert in enumerate(copies(e)):
                visit()
                ident = source + (f"[{idx + 1}]" if e.mcount > 1 else "")
                if mode == "geometry" or (mode == "unpack" and not parents):
                    for number, child in enumerate(children(insert), 1):
                        process(child, f"{ident}/{number}", layer, branch)
                else:
                    art = graphics(insert, parents)
                    if not art:
                        art = [[xy(insert.ocs().to_wcs(insert.dxf.insert))]]
                    add(layer, "INSERT", ident, "block", art, block=name)
            return
        if kind in {"TEXT", "MTEXT"}:
            if len(annotations) >= 3000:
                warn("Additional text labels hidden")
                return
            if kind == "TEXT":
                _, point, _ = e.get_placement()
                x, y = xy(e.ocs().to_wcs(point))
                height = float(e.dxf.height)
                rotation = float(e.dxf.get("rotation", 0))
            else:
                x, y = xy(e.dxf.insert)
                height = float(e.dxf.char_height)
                rotation = float(e.get_rotation())
            label = safe_label(e.plain_text())
            if label and height > 0 and math.isfinite(height) and math.isfinite(rotation):
                annotations.append(
                    dict(text=label, x=x, y=y, height=height, angle=rotation, layer=layer)
                )
            return
        if kind in {"ATTRIB", "ATTDEF", "POINT", "DIMENSION", "LEADER", "MLEADER", "MULTILEADER"}:
            warn("Annotation skipped · " + kind)
            return
        shape = measure(e)
        group = "hatch" if kind == "HATCH" else "area" if shape.area is not None else "length"
        if (
            kind in ("POLYLINE", "LWPOLYLINE")
            and group == "length"
            and math.dist(shape.paths[0][0], shape.paths[0][-1]) < 1e-7
        ):
            warn("Open polyline returns to start · length only")
        add(layer, kind, source, group, shape.paths, shape.length, shape.area)

    def process(e, source, parent="0", parents=()):
        try:
            walk(e, source, parent, parents)
        except InvalidDrawing:
            raise
        except Unsupported as ex:
            warn(str(ex))
        except (
            DXFError,
            ValueError,
            IndexError,
            TypeError,
            KeyError,
            AttributeError,
            ArithmeticError,
            AssertionError,
            NotImplementedError,
        ):
            warn("Unreadable " + e.dxftype())

    model = doc.modelspace()
    for i, entity in enumerate(model):
        process(entity, entity.dxf.get("handle") or f"#{i + 1}")
    if not features or not groups:
        raise InvalidDrawing(
            "No supported measurements in model space. Check layers and block mode."
        )
    if counts["hatch"]:
        warn("Hatches off by default · check for overlapping outlines")
    if any(g["hidden"] for g in groups.values()):
        warn("Off or frozen layers excluded by default")
    if not UNIT_CODES.get(code):
        warn("Unknown drawing unit · choose the original length unit")
    order = dict(area=0, length=1, block=2, hatch=3)
    return dict(
        file=safe_label(re.split(r"[/\\]", filename)[-1]),
        version=version,
        code=code,
        unit=UNIT_CODES.get(code, ""),
        mode=mode,
        layerCount=layer_count,
        modelCount=len(model),
        bounds=extents,
        groups=sorted(groups.values(), key=lambda g: order[g["kind"]]),
        features=features,
        labels=annotations,
        issues=[{"reason": reason, "count": num} for reason, num in issues.items()],
    )
