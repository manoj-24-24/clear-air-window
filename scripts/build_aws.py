"""Build the Lambda deployment folder for Clear Air Window.

Run this before ``sam deploy``:

    .venv/Scripts/python.exe scripts/build_aws.py

It creates ``aws/dist/api/`` containing:
  - the ``backend`` Python package
  - Linux (manylinux) wheels for the packages in backend/requirements-lambda.txt

The script works from Windows, Linux or macOS and never calls AWS.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
DIST_API = ROOT / "aws" / "dist" / "api"
REQUIREMENTS = BACKEND / "requirements-lambda.txt"


def main() -> int:
    if DIST_API.exists():
        shutil.rmtree(DIST_API)
    DIST_API.mkdir(parents=True, exist_ok=True)

    # 1. Copy the backend package (skip caches and tests).
    shutil.copytree(
        BACKEND,
        DIST_API / "backend",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )
    print(f"Copied backend to {DIST_API / 'backend'}")

    # 2. Install Python dependencies as manylinux wheels for Lambda (x86_64, Python 3.12).
    command = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--quiet",
        "--upgrade",
        "--target",
        str(DIST_API),
        "--platform",
        "manylinux2014_x86_64",
        "--implementation",
        "cp",
        "--python-version",
        "3.12",
        "--only-binary=:all:",
        "-r",
        str(REQUIREMENTS),
    ]
    print("Installing Lambda dependencies (manylinux2014_x86_64, Python 3.12)...")
    result = subprocess.run(command)
    if result.returncode != 0:
        print("ERROR: dependency install failed.", file=sys.stderr)
        return result.returncode

    # 3. Remove the __pycache__ folders created by pip, if any.
    for cache_dir in DIST_API.rglob("__pycache__"):
        shutil.rmtree(cache_dir, ignore_errors=True)

    size_mb = sum(f.stat().st_size for f in DIST_API.rglob("*") if f.is_file()) / (1024 * 1024)
    print(f"Build ready: {DIST_API} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
