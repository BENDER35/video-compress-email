#!/usr/bin/env python3
"""Genera el ZIP de la release (sin .git ni archivos de CI)."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.0.0"
PREFIX = f"video-compress-email-{VERSION}"
DESTINATION = ROOT / "release" / f"{PREFIX}.zip"

FILES = [
    "vce.py",
    "README.md",
    "README.en.md",
    "README.ast.md",
    "CHANGELOG.md",
    "LICENSE",
    "docs/GUIA_DIDACTICA_ES.md",
    "docs/TUTORIAL_EN.md",
    "docs/GUIA_DIDAUTICA_AST.md",
    "tests/test_vce.py",
]


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(DESTINATION, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for relative in FILES:
            path = ROOT / relative
            if not path.is_file():
                raise SystemExit(f"Falta el archivo: {relative}")
            zf.write(path, arcname=f"{PREFIX}/{relative}")
    digest = hashlib.sha256(DESTINATION.read_bytes()).hexdigest()
    print(f"ZIP: {DESTINATION}")
    print(f"Tamaño: {DESTINATION.stat().st_size} bytes")
    print(f"SHA256: {digest}")


if __name__ == "__main__":
    main()
