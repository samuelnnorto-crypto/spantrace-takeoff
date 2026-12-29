"""Measurement selection and pricing rules. Excel and the review panel share this calculation."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from drawing import FACTORS

OPTIONS = {
    "area": ("area", "length", "count"),
    "hatch": ("area", "length", "count"),
    "length": ("length", "count"),
    "block": ("count",),
}
CURRENCIES = ("USD", "EUR", "GBP", "CAD", "AUD", "CNY", "NZD", "INR", "SGD")
UNITS = {
    "metric": {"area": "m²", "length": "m", "count": "ea"},
    "imperial": {"area": "ft²", "length": "ft", "count": "ea"},
}


def decimal_input(value, maximum, field):
    if value in (None, ""):
        return Decimal(0)
    raw = str(value)
    if not re.fullmatch(r"\d{1,9}(?:\.\d{1,4})?", raw) or Decimal(raw) > maximum:
        raise ValueError(f"{field} must be between 0 and {maximum} with up to four decimals.")
    return Decimal(raw)


def dimension(feature, metric, scale):
    if metric == "area":
        return feature["area"] * scale * scale
    if metric == "length":
        return feature["length"] * scale
    return 1


def calculate(doc, settings):
    if not isinstance(settings, dict):
        raise ValueError("Supply measurement settings.")
    unit = settings.get("unit", doc["unit"])
    system = settings.get("system", "metric")
    currency = settings.get("currency", "USD")
    if not isinstance(unit, str) or unit not in FACTORS:
        raise ValueError("Select the drawing unit first.")
    if not isinstance(system, str) or system not in UNITS or currency not in CURRENCIES:
        raise ValueError("Check output units or currency.")
    scale = FACTORS[unit] / (1 if system == "metric" else 0.3048)
    excluded = settings.get("excluded", [])
    rules = settings.get("rules", {})
    if not isinstance(excluded, list) or any(
        type(i) is not int or not 0 <= i < len(doc["features"]) or not doc["features"][i]["group"]
        for i in excluded
    ):
        raise ValueError("Unknown object in the exclusion list.")
    excluded = set(excluded)
    if not isinstance(rules, dict) or set(rules) - {g["id"] for g in doc["groups"]}:
        raise ValueError("Unknown layer rule. Reload this drawing.")
    by_group = defaultdict(list)
    for f in doc["features"]:
        if f["group"]:
            by_group[f["group"]].append(f)
    takeoff = []
    totals = {"area": [], "length": [], "count": []}
    grand = Decimal(0)
    used = 0
    for g in doc["groups"]:
        gid = g["id"]
        rule = rules.get(gid, {})
        if not isinstance(rule, dict):
            raise ValueError("Each group requires a valid rule.")
        choices = OPTIONS[g["kind"]]
        metric = rule.get("metric", choices[0])
        enabled = rule.get("enabled", g["default"])
        if type(enabled) is not bool or metric not in choices:
            raise ValueError("This measurement does not apply to the selected objects.")
        rate = decimal_input(rule.get("rate"), 99999999, "Unit price")
        waste = decimal_input(rule.get("waste"), 100, "Allowance")
        objects = by_group[gid]
        selected = [f for f in objects if f["id"] not in excluded]
        qty = math.fsum(dimension(f, metric, scale) for f in selected)
        if not math.isfinite(qty) or qty > 1e15:
            raise ValueError("These measurements are too large. Verify the drawing scale.")
        # Round once at the group level to six places, then price each group to cents.
        amount = Decimal(str(qty)).quantize(Decimal(".000001"), rounding=ROUND_HALF_UP)
        order = (amount * (1 + waste / 100)).quantize(Decimal(".000001"), rounding=ROUND_HALF_UP)
        cost = (
            (rate * order).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            if enabled
            else Decimal(0)
        )
        if enabled:
            grand += cost
            totals[metric].append(qty)
            used += len(selected)
        takeoff.append(
            dict(
                id=gid,
                metric=metric,
                choices=choices,
                unit=UNITS[system][metric],
                enabled=enabled,
                qty=float(amount),
                order=float(order),
                rate=float(rate),
                waste=float(waste),
                cost=float(cost),
                active=len(selected) if enabled else 0,
                size=len(objects),
            )
        )
    return dict(
        rows=takeoff,
        totals={k: round(math.fsum(vals), 6) for k, vals in totals.items()},
        cost=float(grand),
        used=used,
        objects=sum(len(v) for v in by_group.values()),
        factor=scale,
        unit=unit,
        system=system,
        currency=currency,
        excluded=sorted(excluded),
    )
