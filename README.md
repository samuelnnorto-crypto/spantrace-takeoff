# Spantrace

**Trace a quantity from a plan to a spreadsheet.** Open a DXF, inspect what each layer contributes, exclude individual objects and price the remaining work. Each Excel line can be traced back to the drawing.

**从 Excel 清单追溯到图纸上的每个计量对象。** 打开 DXF 图纸后，你可以按图层核对面积、长度和构件数量，排除不在计价范围内的图元，再填写单价和损耗率估算费用。导出的清单保留了图层名称和图元编号，方便逐项复核。

[One-page overview (PDF)](docs/Spantrace.pdf) · [English demo guide](docs/en.md) · [中文使用说明](docs/zh-CN.md) · [Example workbook](samples/alder-takeoff.xlsx) · [Verification notes](docs/verification.md)

![Spantrace showing a dimensioned house plan and seven measured layer groups](docs/cad-main.jpg)

## A takeoff you can check

The sample is a fictional 16 × 10 m house with a 2.4 × 6 m deck. The layers separate finishes, partition centrelines, railing and block instances. Click **Timber** to see the five rooms that make up 123 m². Exclude the bedroom to remove exactly 17 m², then restore it. The underlying drawing stays untouched.

| Sample quantity | What to check in the drawing |
| --- | --- |
| 174.40 m² | 123 m² timber + 37 m² tile + 14.40 m² deck |
| 43.00 m | 32.20 m of trimmed partitions + 10.80 m of railing |
| 17 items | 7 door inserts + 10 window inserts |
| USD 22,028.13 | **Pricing → Use sample rates → Load rates** with all 38 objects included |

The prices are fictional. The sample is an independent demonstration, with no client plans or project data.

## Run it

Use 64-bit Python 3.12. From the repository root in PowerShell, run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --open
```

On macOS or Linux, use `python3.12 -m venv .venv` and `.venv/bin/python` for the last two commands. The server listens on [127.0.0.1:5843](http://127.0.0.1:5843/). Add `--port 0` to choose an available port. Ctrl+C stops the server. Once dependencies are installed, DXF review needs no internet connection, external CAD program or account.

## What is included

- A browser viewer with zoom, pan, text and reference toggles, object inspection and linked group highlighting. [See the narrow layout](docs/cad-mobile.jpg).
- Model-space measurements for LINE, ARC, CIRCLE, 2D POLYLINE, LWPOLYLINE and supported HATCH boundaries. Curved segments use analytical arc lengths and signed segment areas. The preview and ring containment tests use sampled points.
- Three block modes for counting symbols, unpacking a wrapper or measuring transformed geometry. Unknown drawing units require confirmation.
- Metric or imperial output, unit rates, allowances and a three-sheet Excel workbook. Each export is a snapshot. The same Python functions supply the screen and the spreadsheet.
- Three CAD fixtures and scripts to regenerate them. The [optional Windows converter](tools/dwg_to_dxf.py) uses a separately installed AutoCAD Core Console on a disposable copy of a trusted DWG.

![Spantrace highlighting the five measured timber rooms](docs/cad-layer.jpg)

## Scope

This is a 2D takeoff tool. Review scale, units, layers, duplicates and overlaps manually. Unsupported entities are listed in **Import notes**. It does not infer rooms from disconnected lines, resolve external references, model 3D solids or certify quantities for tender. The viewer does not open DWG files directly. See [file limits and measurement assumptions](docs/en.md#scope-and-limits).

## Reproduce the examples and run tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe tools/make_plans.py
.\.venv\Scripts\python.exe tools/export_sample.py
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite exercises CAD geometry, block transforms, units, browser API behavior and the values saved in the example workbook. [Browser assets and their licenses](licenses/README.md) are included locally.
