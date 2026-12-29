# Spantrace · DXF quantity takeoff / DXF 工程量计算

**Trace each quantity from Excel back to the drawing.** Open a DXF, review areas, lengths and counts by layer, and exclude objects outside the scope. Enter rates and allowances to estimate costs. The workbook preserves layer names and object IDs so each quantity can be checked against the plan.

**从 Excel 清单追溯到图纸上的每个计量对象。** 打开 DXF 图纸后，你可以按图层核对面积、长度和构件数量，排除不在计价范围内的图元，再填写单价和损耗率估算费用。导出的清单保留了图层名称和图元编号，方便逐项复核。

[One-page overview (PDF)](docs/Spantrace.pdf) · [English demo guide](docs/en.md) · [Example workbook](samples/alder-takeoff.xlsx) · [Verification notes](docs/verification.md)<br>
[单页英文介绍（PDF）](docs/Spantrace.pdf) · [中文使用说明](docs/zh-CN.md) · [示例工程量清单](samples/alder-takeoff.xlsx) · [验证记录](docs/verification.md)

![A dimensioned house plan with seven measurement groups / 带尺寸标注的住宅平面图及七组工程量](docs/cad-main.jpg)

<a name="a-takeoff-you-can-check"></a>

## A takeoff you can check · 示例工程量核对

The sample is a fictional 16 × 10 m house with a 2.4 × 6 m deck. Separate layers hold the floor finishes, partition centrelines, railing and door and window blocks. Select **Timber** to highlight the five rooms that make up 123 m². Exclude the bedroom to subtract 17 m², then restore it. The source drawing stays unchanged.

示例是一栋虚构的住宅，平面尺寸为 16 × 10 米，另有一处 2.4 × 6 米的露台。地面饰面、隔墙中心线、栏杆和门窗图块分别放在不同图层。点击 **Timber**（木地板），图上会高亮显示合计 123 平方米的五个房间。试着排除卧室，总面积将减少 17 平方米。随后可以恢复该房间，原始图纸始终保持不变。

| Sample quantity<br>示例工程量 | What to check in the drawing<br>图纸核对方法 |
| --- | --- |
| **174.40 m²** | 123 m² of timber + 37 m² of tile + 14.40 m² of decking.<br>木地板 123 平方米，加上地砖 37 平方米和露台铺面 14.40 平方米。 |
| **43.00 m** | 32.20 m of partitions after deducting openings + 10.80 m of railing.<br>扣除门洞后，隔墙中心线长 32.20 米，另有栏杆 10.80 米。 |
| **17 items**<br>17 件 | 7 door inserts + 10 window inserts.<br>门图块 7 个，窗图块 10 个。 |
| **USD 22,028.13** | With all 38 objects included, choose **Pricing → Use sample rates → Load rates**.<br>保留全部 38 个计量对象，依次选择 **Pricing**（计价）、**Use sample rates**（使用示例单价）和 **Load rates**（载入单价）。 |

All prices are fictional. This independent demonstration uses no client plans or project data.

所有单价均为虚构示例。本项目为独立演示，未使用客户图纸或真实项目数据。

<a name="run-it"></a>

## Run it · 本地运行

Use 64-bit Python 3.12. Open PowerShell in the repository root and run the following commands.

请使用 64 位 Python 3.12。在仓库根目录打开 PowerShell，依次运行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --open
```

On macOS or Linux, create the environment with `python3.12 -m venv .venv` and use `.venv/bin/python` in the last two commands. The server listens on [127.0.0.1:5843](http://127.0.0.1:5843/). Add `--port 0` to choose an available port. Press Ctrl+C to stop the server.

在 macOS 或 Linux 上，用 `python3.12 -m venv .venv` 创建虚拟环境，后两条命令中的 Python 路径改用 `.venv/bin/python`。默认访问地址为 [127.0.0.1:5843](http://127.0.0.1:5843/)。在启动命令末尾加上 `--port 0` 可自动选择可用端口。按 Ctrl+C 停止服务。

Once the dependencies are installed, you can review DXF files offline without a CAD application or an account.

安装依赖后即可离线查看和测量 DXF 文件，无需安装 CAD 软件或注册账号。

<a name="what-is-included"></a>

## What is included · 主要功能

- In the **drawing viewer**, zoom, pan, toggle labels and reference geometry, inspect individual objects or select a group to highlight its members. [See the mobile layout](docs/cad-mobile.jpg).<br>
  **图纸查看器**支持缩放、平移、显示或隐藏文字与参考图形。你可以检查单个图元，也可以选中计量组，高亮显示对应图元。[查看手机版界面](docs/cad-mobile.jpg)。
- **Model-space measurements** support LINE, ARC, CIRCLE, 2D POLYLINE, LWPOLYLINE and selected HATCH boundaries. Curved segments use analytical arc lengths and signed circular segment areas. The preview and the checks for nested boundaries use sampled points.<br>
  **模型空间计量**支持直线（LINE）、圆弧（ARC）、圆（CIRCLE）、二维多段线（POLYLINE）、轻量多段线（LWPOLYLINE）及部分填充（HATCH）边界。圆弧长度和带符号的弓形面积按解析公式计算，预览和边界嵌套关系判断使用采样点。
- **Block handling** lets you count top-level symbols, unpack one block level or measure all supported geometry after applying block transformations. If the drawing unit is unknown, confirm it before calculating.<br>
  处理**图块**时，可以按最外层图块计件、仅展开一层图块，或测量图块变换后所有受支持的几何图形。若图纸单位未知，必须先确认单位再计算。
- For **pricing and export**, choose metric or imperial units, enter rates and allowances, and export a three-sheet Excel workbook. The app uses the same Python functions for the screen and the workbook. Each export captures the values at that moment.<br>
  **计价与导出**支持公制和英制。你可以填写单价和损耗率，并导出含三张工作表的 Excel 文件。界面和工作簿使用同一套 Python 函数计算。每次导出都保存当时的数值。
- The project includes **three DXF samples** and the scripts that generate them. The [optional Windows converter](tools/dwg_to_dxf.py) uses a separately installed AutoCAD Core Console to convert a temporary copy of a trusted DWG.<br>
  项目提供**三份 DXF 示例图纸**及其生成脚本。[可选的 Windows 转换工具](tools/dwg_to_dxf.py)调用另行安装的 AutoCAD Core Console，在临时副本上转换可信的 DWG 文件。

![Five timber rooms highlighted on the plan / 图纸中高亮显示的五个木地板房间](docs/cad-layer.jpg)

<a name="scope"></a>

## Scope · 适用范围

Spantrace measures 2D geometry. Check scale, units, layers, duplicate entities and overlapping shapes manually. Review **Import notes** for unsupported entities. The app does not infer rooms from disconnected lines, resolve external references, model 3D solids or certify quantities for tender. The viewer accepts DXF directly. Convert DWG files before opening them. See [file limits and measurement assumptions](docs/en.md#scope-and-limits).

Spantrace 用于二维图形计量。请人工核对比例、单位、图层、重复图元和重叠区域，并在 **Import notes**（导入说明）中查看不支持的图元。程序不从断开的线段推断房间边界，不解析外部参照，也不处理三维实体建模。用于投标的工程量仍需专业复核。工作台直接读取 DXF，DWG 须先转换。详见[文件限制与计量前提](docs/zh-CN.md#使用边界)。

<a name="reproduce-the-examples-and-run-tests"></a>

## Reproduce the examples and run tests · 复现示例与运行测试

From the project root, install the development dependencies, regenerate the three drawings and example workbook, then run the tests.

在项目根目录安装开发依赖，重新生成三张图纸及示例工作簿，然后运行测试。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe tools/make_plans.py
.\.venv\Scripts\python.exe tools/export_sample.py
.\.venv\Scripts\python.exe -m pytest -q
```

Tests cover CAD geometry, block transformations, units, browser API behavior and the values saved in the example workbook. The project includes [browser assets and their licenses](licenses/README.md) locally.

测试涵盖 CAD 几何计算、图块变换、单位换算、浏览器与后端的接口行为，以及示例工作簿中的数值。[前端资源及其许可说明](licenses/README.md)随项目一并提供。
