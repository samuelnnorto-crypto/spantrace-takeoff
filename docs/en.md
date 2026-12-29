# Spantrace · Demo guide

[Project overview](../README.md) · [One-page overview (PDF)](Spantrace.pdf) · [中文说明](zh-CN.md) · [Sample DXF](../samples/01-alder-house.dxf) · [Sample Excel file](../samples/alder-takeoff.xlsx)

A contractor wants to check which rooms are included in a flooring estimate. This walkthrough starts with the quantity in the schedule, locates the relevant rooms in the drawing and follows a change through to Excel. The project and all prices are fictional.

## Start the application

For the Windows portable edition, extract the entire archive and run **03-Spantrace.cmd**. For the source edition, follow [Run it](../README.md#run-it). Keep the terminal open. The app starts with Alder House. No CAD license is needed to review the included DXF files.

## Present the sample in two minutes

1. **Read the plan.** At the top of the schedule, check **174.40 m²**, **43.00 m** and **17 pcs**. The footer shows **38 / 38 objects included**. The area comes from nine measured polygons. The length comes from eleven partition lines and one railing. Only doors and windows contribute to the item count.
2. **Show the source of a number.** Click **Timber** in **Quantities**. Five rooms light up. Their areas are 36, 20, 30, 20 and 17 m². They sum to **123.00 m²**. Change **Basis → Perimeter** to check the sum of the five room boundaries, **98.80 m**. Shared edges are counted for both rooms. Switch back to **Area** and close the selection.
3. **Make a scope change.** Click the interior of the upper-right bedroom and choose **Exclude object**. The total area drops to **157.40 m²**. The lengths and door and window counts stay the same. Click **Restore object** and close the selection.
4. **Price the current scope.** Choose **Pricing → Use sample rates → Load rates**. For timber, 123 m² with an 8% allowance gives 132.84 m². At USD 62 per m², that line costs USD 8,236.08. The complete estimate is **USD 22,028.13**.
5. **Hand over the calculation.** Choose **Export Excel**. Compare it with the [example workbook](../samples/alder-takeoff.xlsx) and filter **Objects** by `Q-TIMBER` to see the five individual DXF IDs.

![Illustrative rates, allowances and total for Alder House](cad-prices.jpg)

### Suggested presentation

> This estimate includes five rooms with timber flooring. If the client takes the bedroom out of scope, I can click it on the plan and see exactly 17 square metres drop out. The drawing stays intact. I can show the client which objects were included, what allowance I applied and how I reached the price.

## Read the exported workbook

| Sheet | Purpose |
| --- | --- |
| Quantities | One line per measurement group, with net quantity, allowance, order quantity, unit rate and cost. Disabled groups contribute zero. |
| Objects | Source identifier, layer, entity type, inclusion state, length, area and selected quantity. A slash in the ID marks a child of an expanded block. |
| Import notes | File name, units, block policy, totals, rounding rules and skipped entities. |

Rates apply to the displayed schedule unit. Quantities are rounded to six decimal places per group before pricing. The order quantity is rounded again to six places and each cost to cents. An allowance changes the order quantity and cost. It leaves net quantities unchanged. Fractional count allowances stay fractional, so check purchasing increments separately. Changing currency clears rates and allowances. No exchange rate is applied. To revise a snapshot, adjust the inputs in the app and export again.

## Open a drawing

Use **Open DXF** or drop one DXF into the viewer. Verify a known dimension first. Check whether the drawing is in millimetres, metres, feet or another supported unit. **Measurement settings** controls the original drawing unit, the output system and block handling. For a millimetre plan, keep `mm` as the input even if the required schedule is in feet. **Imperial** shows **1,877.23 ft²** and **141.08 ft** on the sample. Changing the output system clears pricing.

- **Count top-level symbols** counts an INSERT once. Its drawn lines are a visual aid.
- **Unpack one level** works for an entire floor wrapped in one block. Open [Wrapped plan](../samples/03-wrapped-unitless.dxf), choose **mm** and **Unpack one level**, then **Apply settings**. This recovers the original 38 objects. Without a known unit, the app blocks export.
- **Measure all block geometry** follows nested blocks and measures supported transformed geometry. Symbol lines can then add to the schedule. Review the resulting layers before use. A block-mode change resets exclusions and prices.

In [Curved courtyard](../samples/02-curved-courtyard.dxf), enable the **Tile** hatch to see an 8 × 6 m rectangle minus a 2 × 2 m hole. Its net area is **44.00 m²**, with **36.00 m** of boundary including the hole. The deck has a semicircular end. The curved example starts with hatches excluded to avoid counting the same surface twice.

### Navigation

Drag to pan and use the wheel to zoom. **F** fits the drawing, **H** switches to pan, **V** returns to selection, **+** and **−** zoom, and **Esc** clears a selection. Use **Aa** to hide labels. Filter by layer, block name or measurement type. **All on** and **All off** act on the currently visible filter results. Checking a group does not restore individual exclusions. **Reset** clears both the exclusions and the price inputs.

### Optional DWG conversion

Use a CAD application to save a DXF, or run the optional helper explicitly on Windows with a licensed, working AutoCAD Core Console. Use trusted drawings only. From the source project folder, replace the example paths with your own.

```powershell
.\.venv\Scripts\python.exe tools/dwg_to_dxf.py "C:\Plans\Project.dwg" -o "C:\Plans\Review.dxf"
```

If auto-detection fails, add `--console "C:\Program Files\Autodesk\AutoCAD 2026\accoreconsole.exe"` with the actual installed path. The helper copies the DWG to a temporary directory, runs the conversion on that copy and refuses to overwrite an output. A drawing with external dependencies may look different when isolated. Open the result and confirm dimensions and layer visibility. [Read the native round-trip check](verification.md).

## Scope and limits

- The browser sends a drawing to the server on the same computer. The app keeps at most four parsed drawings in memory. Inactive keys expire after an hour on the next lookup. Reloading the page opens the sample. Export before switching drawings or closing the app.
- The reader accepts ASCII and binary DXF, with a 12 MiB file limit, 25,000 object visits including expanded blocks, 260,000 preview points and 500 measurement groups. Export a smaller model-space selection if needed.
- The schedule uses supported XY geometry. A closed polyline can supply area, perimeter or count. Open polylines stay open even if their endpoints coincide. Unsupported curves, tilted geometry, 3D solids, layouts and external drawings require separate review.
- Layers starting with `REF-`, `REF_`, `XREF-` or `DEFPOINTS` provide reference graphics only. Hatches and groups on frozen or off layers start disabled. Text and dimensions never create quantities. The drawing preview is simplified.
- Independent shapes are added separately. Overlapping objects can double the quantity. Near-touching curved hatch boundaries deserve visual review because containment is checked on sampled paths. Confirm units, scale, exclusions and import notes before relying on an estimate.
