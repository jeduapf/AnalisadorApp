"""Build script to package desktop_runner.py as a standalone Windows executable."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

EXCLUDES = [
    "streamlit",
    "pyarrow",
    "altair",
    "pydeck",
    "PIL",
    "scipy",
    "matplotlib",
    "tornado",
    "IPython",
    "jupyter",
    "pytest",
    "mypy",
    "ruff",
]


def main() -> int:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--name",
        "AnalisadorMAR722",
        "--paths",
        str(ROOT),
    ]
    for mod in EXCLUDES:
        cmd.extend(["--exclude-module", mod])
    cmd.append(str(ROOT / "desktop_runner.py"))

    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(ROOT))


if __name__ == "__main__":
    sys.exit(main())
