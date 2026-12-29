"""End-to-end expectations for the fixtures, pricing, XLSX and local API."""

from io import BytesIO
from math import pi
from pathlib import Path

import openpyxl
import pytest
from app import Drawings, create_app
from boq import export_boq
from drawing import MAX_BYTES, InvalidDrawing, read_drawing
from takeoff import calculate
from tools.dwg_to_dxf import convert
from tools.export_sample import example_settings

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
HEADERS = {"X-Local-App": "spantrace"}


def fixture(n, mode="symbols"):
    file = next(SAMPLES.glob(f"{n:02}-*.dxf"))
    return read_drawing(file.read_bytes(), file.name, mode)


@pytest.fixture(scope="module")
def house():
    return fixture(1)


def group_id(doc, layer):
    return next(g["id"] for g in doc["groups"] if g["layer"] == layer)


def test_demo_schedule(house):
    report = calculate(house, example_settings(house))
    assert house["unit"] == "mm" and not house["issues"]
    assert report["used"] == report["objects"] == 38
    assert report["totals"] == dict(area=174.4, length=43, count=17)
    assert [row["qty"] for row in report["rows"]] == [123, 37, 14.4, 32.2, 10.8, 7, 10]
    assert [row["cost"] for row in report["rows"]] == [
        8236.08,
        1953.60,
        1315.44,
        2468.13,
        1334.88,
        2170,
        4550,
    ]
    assert report["cost"] == 22028.13
    assert report["rows"][4]["order"] == 11.124


def test_exclude_restore_and_disable(house):
    room = next(f for f in house["features"] if f["layer"] == "Q-TIMBER" and f["area"] == 17000000)
    s = {"excluded": [room["id"], room["id"]]}
    res = calculate(house, s)
    assert res["totals"]["area"] == 157.4
    assert res["used"] == 37
    s["rules"] = {room["group"]: {"enabled": False, "rate": "3.4"}}
    res = calculate(house, s)
    assert res["used"] == 33 and res["totals"]["area"] == 51.4 and res["cost"] == 0
    assert calculate(house, {})["totals"]["area"] == 174.4


def test_metric_and_imperial_conversions_and_rounding(house):
    feet = calculate(house, {"system": "imperial"})
    assert feet["totals"]["area"] == round(174.4 / 0.3048**2, 6)
    assert feet["totals"]["length"] == round(43 / 0.3048, 6)
    assert feet["totals"]["count"] == 17
    door = group_id(house, "Q-DOORS")
    cost = calculate(house, {"rules": {door: {"rate": "0.015"}}})
    assert cost["cost"] == 0.11


def test_perimeter_uses_boundary_length_only(house):
    settings = {"rules": {group_id(house, "Q-TIMBER"): {"metric": "length"}}}
    assert calculate(house, settings)["totals"] == dict(area=51.4, length=141.8, count=17)


def test_unitless_wrapper_requires_input_before_export(house):
    raw = fixture(3)
    assert raw["unit"] == ""
    with pytest.raises(ValueError, match="drawing unit"):
        export_boq(raw, {})
    assert calculate(raw, {"unit": "mm"})["totals"] == dict(area=0, length=0, count=1)
    expanded = fixture(3, "unpack")
    assert calculate(expanded, {"unit": "mm"})["totals"] == calculate(house, {})["totals"]


def test_hatch_area_and_curved_lengths():
    doc = fixture(2)
    default = calculate(doc, {})
    assert default["used"] == 3
    assert default["totals"]["area"] == round(8 + pi / 2 + pi * 0.75**2, 6)
    assert default["totals"]["length"] == round(pi, 6)
    hatch = group_id(doc, "Q-TILE")
    rule = {"enabled": True}
    settings = {"rules": {hatch: rule}}
    with_hatch = calculate(doc, settings)
    assert with_hatch["totals"]["area"] == round(8 + pi / 2 + pi * 0.75**2 + 44, 6)
    rule["metric"] = "length"
    assert calculate(doc, settings)["totals"]["length"] == round(pi + 36, 6)


@pytest.mark.parametrize("value", ["-1", "NaN", "1e5", "12.12345", "100000000", True])
def test_reject_invalid_prices(house, value):
    with pytest.raises(ValueError, match="Unit price"):
        calculate(house, {"rules": {"g1": {"rate": value}}})


def test_reject_bad_settings(house):
    reference = next(f["id"] for f in house["features"] if not f["group"])
    for s in (
        None,
        {"unit": "inch?"},
        {"system": "decimal"},
        {"currency": "ZZZ"},
        {"excluded": [reference]},
        {"excluded": [-1]},
        {"excluded": [True]},
        {"rules": {"g900": {}}},
        {"rules": {"g1": {"enabled": "N"}}},
        {"rules": {"g1": {"waste": 101}}},
        {"rules": {group_id(house, "Q-DOORS"): {"metric": "area"}}},
    ):
        with pytest.raises(ValueError):
            calculate(house, s)


def as_values(book):
    return {s.title: list(s.values) for s in book}


def test_example_workbook_matches_recalculation(house):
    saved = openpyxl.load_workbook(SAMPLES / "alder-takeoff.xlsx")
    fresh = openpyxl.load_workbook(BytesIO(export_boq(house, example_settings(house))))
    assert as_values(fresh) == as_values(saved)
    assert fresh.sheetnames == ["Quantities", "Objects", "Import notes"]
    assert fresh.active["K13"].value == 22028.13
    assert fresh["Objects"].max_row == 42
    assert fresh["Quantities"]["F5"].value == 123
    assert fresh["Quantities"]["H5"].value == 0.08
    assert fresh["Quantities"]["I5"].value == 132.84


def test_handles_and_exclusions_in_workbook():
    doc = fixture(1)
    obj = doc["features"][0]
    settings = {"excluded": [obj["id"]]}
    w = openpyxl.load_workbook(BytesIO(export_boq(doc, settings)))
    assert w["Objects"]["A5"].value == obj["handle"]
    assert w["Objects"]["E5"].value == "Excluded"
    assert w["Objects"]["I5"].value == 0
    assert w["Quantities"]["F5"].value == 87


def test_excel_preserves_untrusted_text_as_plain_cells():
    doc = fixture(1)
    doc["groups"][0]["layer"] = "=1+2"
    doc["file"] = "https://example.org/demo.dxf"
    w = openpyxl.load_workbook(BytesIO(export_boq(doc, {})))
    assert w.active["A5"].value == "=1+2" and w.active["A5"].data_type == "s"
    assert w["Import notes"]["B5"].hyperlink is None


def test_reject_invalid_drawings():
    for raw in (b"", b"AC1032-not-a-dxf", b"0\nSECTION\n", b"foo", b"x" * (MAX_BYTES + 1)):
        with pytest.raises(InvalidDrawing):
            read_drawing(raw, "demo.dxf")
    with pytest.raises(InvalidDrawing):
        fixture(1, "other")


def test_local_api():
    client = create_app().test_client()
    assert client.get("/").status_code == 200
    assert client.get("/api/health").json == {"app": "spantrace", "status": "ready"}
    sample = client.get("/samples/0").data
    assert client.get("/samples/10").status_code == 404
    assert client.post("/api/read", data={"sample": 0}).status_code == 403
    assert (
        client.post(
            "/api/read", headers={**HEADERS, "Origin": "https://example.org"}, data={"sample": 0}
        ).status_code
        == 403
    )
    response = client.post(
        "/api/read", headers=HEADERS, data={"file": (BytesIO(sample), "input.dxf")}
    )
    assert response.status_code == 200 and response.json["model"]["file"] == "input.dxf"
    data = {"token": response.json["token"], "settings": example_settings(response.json["model"])}
    assert client.post("/api/calculate", headers=HEADERS, json=data).json["cost"] == 22028.13
    exported = client.post("/api/export", headers=HEADERS, json=data)
    assert openpyxl.load_workbook(BytesIO(exported.data)).active["K13"].value == 22028.13
    assert client.post("/api/release", headers=HEADERS, json=data).json["ok"]
    assert client.post("/api/export", headers=HEADERS, json=data).status_code == 410


def test_api_keeps_exports_blocked_on_an_unknown_unit():
    client = create_app().test_client()
    body = client.post("/api/read", headers=HEADERS, data={"sample": "2", "mode": "unpack"}).json
    assert body["report"] is None
    data = {"token": body["token"]}
    assert client.post("/api/export", headers=HEADERS, json=data).status_code == 422
    data["settings"] = {"unit": "mm"}
    assert client.post("/api/calculate", headers=HEADERS, json=data).json["used"] == 38
    for value in ["99", "-1", "not-a-sample"]:
        assert client.post("/api/read", headers=HEADERS, data={"sample": value}).status_code == 400


def test_lru_capacity():
    objects = Drawings(capacity=2)
    first, second = objects.put("A"), objects.put("B")
    assert objects.get(first) == "A"
    objects.put("C")
    assert second not in objects.data and first in objects.data


def test_converter_checks_header_and_does_not_overwrite(tmp_path):
    src = tmp_path / "a.dwg"
    dest = tmp_path / "a.dxf"
    src.write_bytes(b"test")
    with pytest.raises(ValueError, match="header"):
        convert(src, dest)
    dest.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        convert(src, dest)
    assert dest.read_bytes() == b"existing" and src.read_bytes() == b"test"
