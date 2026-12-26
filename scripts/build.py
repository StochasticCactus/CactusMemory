"""Build on the destination OS. No weights or user data are bundled."""

import os
import shutil
import ssl
import subprocess
import sys
from pathlib import Path

from notices import collect
from package import package
from reportlab.pdfgen.canvas import Canvas

mac = sys.platform == "darwin"
name = "CactusMemory" if mac else "cactusmemory"
notices = Path("build/notices")
collect(notices)
args = [
    sys.executable,
    "-m",
    "PyInstaller",
    "--noconfirm",
    "--add-data",
    f"{notices}{os.pathsep}notices",
    "--clean",
    "--windowed",
    "--name",
    name,
    "--onedir",
    "--collect-binaries",
    "onnxruntime",
    "--exclude-module",
    "onnx",
    "--exclude-module",
    "pytest",
    "--exclude-module",
    "IPython",
    "--exclude-module",
    "matplotlib",
    "--exclude-module",
    "tkinter",
    "--exclude-module",
    "PySide6.QtWebEngineCore",
    "--exclude-module",
    "PySide6.QtQml",
    "--exclude-module",
    "huggingface_hub",
    "--exclude-module",
    "sympy",
    "--exclude-module",
    "scipy",
    "--exclude-module",
    "torch",
]
# Some Python builds load a mandatory certificate rejection list relative to
# ssl.py. PyInstaller follows imports but cannot infer this data dependency.
rejection_list = Path(ssl.__file__).with_name("codex-rejected-cas.pem")
if rejection_list.is_file():
    args += ["--add-data", f"{rejection_list}{os.pathsep}."]

if mac:
    args += ["--osx-bundle-identifier", "org.cactusmemory.CactusMemory"]
else:
    args += ["--collect-submodules", "Xlib"]
subprocess.run([*args, "scripts/launch.py"], check=True)
dist = Path("dist")
if mac:
    binary = dist / "CactusMemory.app/Contents/MacOS/CactusMemory"
else:
    binary = dist / name / name
    for file in [
        "install.sh",
        "org.cactusmemory.CactusMemory.desktop",
        "cactusmemory.svg",
    ]:
        shutil.copyfile(Path("scripts") / file, binary.parent / file)
pdf = dist / "smoke.pdf"
canvas = Canvas(str(pdf))
canvas.drawString(50, 500, "A synthetic page for Qt PDF")
canvas.save()
args = [str(binary), "--smoke", str(pdf.resolve())]
if model := os.environ.get("CACTUS_TEST_MODEL"):
    args += ["--model", model]
subprocess.run(
    args, check=True, timeout=120, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}
)
package(dist)
