"""A frozen quantity schedule with a per-object audit sheet and import notes."""

from __future__ import annotations

from io import BytesIO

import xlsxwriter
from takeoff import UNITS, calculate, dimension


def export_boq(doc, settings):
    result = calculate(doc, settings)
    m = result["system"]
    unit = UNITS[m]
    scale = result["factor"]
    cur = result["currency"]
    groups = {g["id"]: g for g in doc["groups"]}
    rules = {row["id"]: row for row in result["rows"]}
    excluded = set(result["excluded"])
    out = BytesIO()
    with xlsxwriter.Workbook(
        out, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        book.set_properties({"title": "Quantity takeoff", "author": "Spantrace"})
        title = book.add_format(
            {
                "bold": True,
                "bg_color": "#142338",
                "font_color": "#C5F67F",
                "font_size": 16,
                "valign": "vcenter",
                "indent": 1,
            }
        )
        subtitle = book.add_format(
            {
                "bg_color": "#E1EBF2",
                "font_color": "#243D50",
                "text_wrap": True,
                "valign": "vcenter",
                "indent": 1,
            }
        )
        header = book.add_format(
            {
                "bold": True,
                "bg_color": "#284761",
                "font_color": "#FFFFFF",
                "valign": "vcenter",
                "indent": 1,
            }
        )
        final = book.add_format(
            {
                "bold": True,
                "bg_color": "#DDF6C6",
                "font_color": "#183327",
                "valign": "vcenter",
                "indent": 1,
                "num_format": "#,##0.00",
            }
        )
        fmt = {}
        for i, color in enumerate(["#FFFFFF", "#F1F5F9"]):
            for name, pat in {
                "plain": None,
                "number": "#,##0.0000",
                "price": "#,##0.00##",
                "cash": "#,##0.00",
                "pct": "0.00%",
                "integer": "0",
            }.items():
                spec = {
                    "bg_color": color,
                    "font_color": "#1B3245",
                    "valign": "vcenter",
                    "indent": 1,
                    "font_size": 10,
                }
                if pat:
                    spec["num_format"] = pat
                else:
                    spec["text_wrap"] = True
                fmt[(i, name)] = book.add_format(spec)

        def table(name, desc, columns, rows):
            sheet = book.add_worksheet(name)
            sheet.set_tab_color("#297B7C" if name == "Quantities" else "#467493")
            sheet.hide_gridlines(2)
            sheet.set_landscape()
            sheet.fit_to_pages(1, 0)
            sheet.freeze_panes(4, 2)
            sheet.repeat_rows(0, 3)
            sheet.set_row(0, 40)
            sheet.merge_range(0, 0, 0, len(columns) - 1, "SPANTRACE   /   " + name, title)
            sheet.set_row(1, 36)
            sheet.merge_range(1, 0, 1, len(columns) - 1, desc, subtitle)
            sheet.set_row(3, 26)
            for j, (label, width, _) in enumerate(columns):
                sheet.set_column(j, j, width)
                sheet.write(3, j, label, header)
            for i, row in enumerate(rows):
                sheet.set_row(i + 4, 36 if name == "Import notes" else 30)
                for j, val in enumerate(row):
                    sheet.write(i + 4, j, val, fmt[(i % 2, columns[j][2])])
            if rows:
                sheet.autofilter(3, 0, len(rows) + 3, len(columns) - 1)
            sheet.set_footer("&LSpantrace    /    Review before use&R&P of &N")
            return sheet

        data = []
        for row in result["rows"]:
            g = groups[row["id"]]
            data.append(
                [
                    g["layer"],
                    g["block"] or g["kind"].title(),
                    "On" if row["enabled"] else "Off",
                    row["metric"].title(),
                    row["active"],
                    row["qty"] if row["enabled"] else 0,
                    row["unit"],
                    row["waste"] / 100,
                    row["order"] if row["enabled"] else 0,
                    row["rate"],
                    row["cost"],
                ]
            )
        schedule = table(
            "Quantities",
            f"{doc['file']}   /   Input {result['unit']}   /   {m.title()}   /   {result['used']} of {result['objects']} objects included. Allowance applies to pricing only.",
            [
                ("Layer", 27, "plain"),
                ("Group", 23, "plain"),
                ("Use", 12, "plain"),
                ("Basis", 15, "plain"),
                ("Objects", 14, "integer"),
                ("Net quantity", 21, "number"),
                ("Unit", 12, "plain"),
                ("Allowance", 17, "pct"),
                ("With allowance", 22, "number"),
                ("Rate " + cur, 18, "price"),
                ("Cost " + cur, 20, "cash"),
            ],
            data,
        )
        t = len(data) + 5
        schedule.set_row(t, 30)
        schedule.merge_range(
            t, 0, t, 9, f"Estimated total  /  {cur}   •   Snapshot of active groups only", final
        )
        schedule.write(t, 10, result["cost"], final)

        items = []
        for f in doc["features"]:
            if not f["group"]:
                continue
            rule = rules[f["group"]]
            reason = (
                "Group off"
                if not rule["enabled"]
                else "Excluded"
                if f["id"] in excluded
                else "Included"
            )
            items.append(
                [
                    f["handle"],
                    f["layer"],
                    f["entity"],
                    f["block"],
                    reason,
                    f["length"] * scale if f["kind"] != "block" else None,
                    f["area"] * scale * scale if f["area"] is not None else None,
                    rule["metric"].title(),
                    dimension(f, rule["metric"], scale) if reason == "Included" else 0,
                    rule["unit"],
                ]
            )
        table(
            "Objects",
            "Lengths for closed shapes include the perimeter. The selected basis alone determines the quantity. A slash in an ID denotes a child of an expanded block.",
            [
                ("DXF ID / path", 22, "plain"),
                ("Layer", 27, "plain"),
                ("Entity", 19, "plain"),
                ("Block", 23, "plain"),
                ("State", 18, "plain"),
                ("Length " + unit["length"], 19, "number"),
                ("Area " + unit["area"], 19, "number"),
                ("Basis", 15, "plain"),
                ("Included qty", 19, "number"),
                ("Unit", 11, "plain"),
            ],
            items,
        )
        info = [
            ["Source", doc["file"], "DXF version " + doc["version"] + " • Model space only"],
            [
                "Input unit",
                result["unit"],
                f"Declared INSUNITS = {doc['code']}. "
                + ("User override." if doc["unit"] != result["unit"] else "Matched header."),
            ],
            [
                "Block mode",
                doc["mode"],
                "Symbol geometry is a preview. Only the selected block level contributes.",
            ],
            [
                "Feature count",
                f"{result['used']} / {result['objects']}",
                "Reference graphics, labels and skipped objects are outside this count.",
            ],
            [
                "Net area",
                f"{result['totals']['area']:.6f} " + unit["area"],
                "From enabled groups with area basis.",
            ],
            [
                "Net length",
                f"{result['totals']['length']:.6f} " + unit["length"],
                "From enabled groups with length basis.",
            ],
            ["Object count", str(int(result["totals"]["count"])), "From groups with count basis."],
            [
                "Rates",
                cur,
                "User inputs or illustrative sample prices. Check prices, allowances and exclusions.",
            ],
            [
                "Precision",
                "6 decimals",
                "Group quantities and adjusted quantities are rounded to six decimal places before pricing. Each line cost is rounded to cents.",
            ],
            [
                "Scope",
                "2D XY",
                "Overlapping shapes are added independently. Hatches are off by default. Check the drawing scale and all layer rules before use.",
            ],
        ]
        info.extend([["Import notice", str(v["count"]), v["reason"]] for v in doc["issues"]])
        table(
            "Import notes",
            "Review the measurement assumptions and unsupported entities before using this schedule.",
            [
                ("Subject", 24, "plain"),
                ("Value / count", 38, "plain"),
                ("Interpretation", 80, "plain"),
            ],
            info,
        )
    return out.getvalue()
