"""Produce the same example workbook as Pricing > Use sample rates > Export Excel."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boq import export_boq
from drawing import read_drawing
from takeoff import calculate

# USD per selected unit, then a percent allowance. For demonstration only.
RATES = {
    "Q-TIMBER": (62, 8),
    "Q-TILE": (48, 10),
    "Q-DECK": (87, 5),
    "Q-PARTITIONS": (73, 5),
    "Q-RAILING": (120, 3),
    "Q-DOORS": (310, 0),
    "Q-WINDOWS": (455, 0),
}


def example_settings(doc):
    rules = {}
    for group in doc["groups"]:
        price, allowance = RATES[group["layer"]]
        rules[group["id"]] = {"rate": price, "waste": allowance}
    return {"currency": "USD", "rules": rules}


if __name__ == "__main__":
    source = ROOT / "samples" / "01-alder-house.dxf"
    doc = read_drawing(source.read_bytes(), source.name)
    settings = example_settings(doc)
    report = calculate(doc, settings)
    assert report["cost"] == 22028.13
    target = source.with_name("alder-takeoff.xlsx")
    target.write_bytes(export_boq(doc, settings))
    print(f"{target.name} / {report['used']} objects / USD {report['cost']:,.2f}")
