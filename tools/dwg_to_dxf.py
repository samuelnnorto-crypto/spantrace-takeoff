"""Optional, explicit conversion of a trusted local DWG with AutoCAD Core Console.

Only this command starts a native CAD process. The web app never runs it.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def installed_consoles():
    """Look in registered AutoCAD installations, then the standard install folder."""
    if os.name != "nt":
        return
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Autodesk\AutoCAD") as root:
            versions = [winreg.EnumKey(root, i) for i in range(winreg.QueryInfoKey(root)[0])]
            for version in sorted(versions, reverse=True):
                with winreg.OpenKey(root, version) as edition:
                    for i in range(winreg.QueryInfoKey(edition)[0]):
                        try:
                            with winreg.OpenKey(edition, winreg.EnumKey(edition, i)) as product:
                                folder = winreg.QueryValueEx(product, "AcadLocation")[0]
                                if folder and Path(folder).is_absolute():
                                    yield Path(folder) / "accoreconsole.exe"
                        except OSError:
                            continue
    except OSError:
        pass
    if os.getenv("ProgramFiles"):
        root = Path(os.environ["ProgramFiles"]) / "Autodesk"
        yield from sorted(root.glob("AutoCAD */accoreconsole.exe"), reverse=True)


def console_path(override=None):
    explicit = override or os.getenv("ACCORECONSOLE")
    candidates = [Path(explicit)] if explicit else installed_consoles()
    for exe in candidates:
        if exe.name.lower() == "accoreconsole.exe" and exe.is_file():
            return exe.resolve()
    raise ValueError(
        "AutoCAD Core Console was not found. Set --console to the installed accoreconsole.exe."
    )


def convert(source: Path, destination: Path, console=None):
    source = source.expanduser().resolve(strict=True)
    destination = destination.expanduser().absolute()
    if source.suffix.lower() != ".dwg" or destination.suffix.lower() != ".dxf":
        raise ValueError("Select a DWG input and a DXF output.")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Output already exists. Choose a new DXF name.")
    if not destination.parent.is_dir():
        raise ValueError("Choose an existing output directory.")
    with source.open("rb") as read:
        if not re.fullmatch(rb"AC10[0-9]{2}", read.read(6)):
            raise ValueError("The file does not have a supported DWG header.")
    if os.name != "nt":
        raise ValueError("DWG conversion needs an installed Windows version of AutoCAD.")
    exe = console_path(console)
    with tempfile.TemporaryDirectory(prefix="spantrace-") as directory:
        tmp = Path(directory)
        working = tmp / "drawing.dwg"
        script = tmp / "export.scr"
        generated = tmp / "schedule.dxf"
        shutil.copyfile(source, working)
        # Keep all user input out of the command script. Use a disposable copy only.
        script.write_bytes(
            b"_.AUDIT\r\n_No\r\n_.DXFOUT\r\nschedule.dxf\r\n16\r\n_.QUIT\r\n_Yes\r\n"
        )
        result = subprocess.run(
            [str(exe), "/i", str(working), "/s", str(script), "/l", "en-US"],
            shell=False,
            cwd=tmp,
            timeout=120,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode or not generated.is_file():
            raise RuntimeError(
                "AutoCAD conversion did not complete. Check the installation or export DXF manually."
            )
        with generated.open("rb") as handle:
            if b"SECTION" not in handle.read(4096):
                raise RuntimeError("The console did not produce an ASCII DXF.")
            handle.seek(max(0, generated.stat().st_size - 1024))
            if b"EOF" not in handle.read():
                raise RuntimeError("The converted file is incomplete.")
        with generated.open("rb") as handle, destination.open("xb") as result_file:
            shutil.copyfileobj(handle, result_file)
    return destination


def main():
    parser = argparse.ArgumentParser(
        description="Make a DXF from a trusted DWG using installed AutoCAD on Windows."
    )
    parser.add_argument("source", type=Path, help="Trusted local DWG")
    parser.add_argument(
        "-o", "--output", type=Path, help="New output path. Defaults to the same stem with .dxf."
    )
    parser.add_argument("--console", type=Path, help="Path to the installed accoreconsole.exe")
    args = parser.parse_args()
    try:
        target = convert(args.source, args.output or args.source.with_suffix(".dxf"), args.console)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Conversion failed. {exc}\n")
    print(f"Created {target}")
    print("Review units, layers, external references and geometry in the converted DXF.")


if __name__ == "__main__":
    main()
