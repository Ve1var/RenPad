#!/usr/bin/env python3
"""Create the GitHub release ZIP with standard forward-slash paths.

Usage:
    python tools/make_release_zip.py release/RenPad release/RenPad-1.2.0-windows-x64.zip

The source folder becomes the single top-level folder inside the archive.
Only files are stored; the destination is written atomically and must not be
inside the source folder.
"""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Archive a release folder into a ZIP with forward-slash entry names."
    )
    parser.add_argument("source", type=Path, help="Folder to archive (becomes the top-level ZIP folder)")
    parser.add_argument("destination", type=Path, help="Output .zip file outside the source folder")
    args = parser.parse_args()

    source = args.source.resolve()
    destination = args.destination.resolve()

    if not source.is_dir():
        parser.error(f"Source folder does not exist: {source}")
    if destination.suffix.lower() != ".zip":
        parser.error("Destination must end with .zip")
    if destination == source or source in destination.parents:
        parser.error("Destination ZIP must not be inside the folder being archived")

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    files = sorted(path for path in source.rglob("*") if path.is_file())
    try:
        with zipfile.ZipFile(
            temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as archive:
            for path in files:
                relative = path.relative_to(source).as_posix()
                archive.write(path, f"{source.name}/{relative}")
        temporary.replace(destination)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise

    print(f"ZIP ready: {destination}")
    print(f"  files: {len(files)}")
    print(f"  size: {destination.stat().st_size} bytes ({destination.stat().st_size / 1048576:.2f} MB)")
    print(f"  top-level folder: {source.name}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
