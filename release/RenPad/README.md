# RenPad 1.2.2 — portable Windows release folder

This folder is the **ready-to-archive release directory** for RenPad 1.2.2. The build script puts `RenPad.exe` and its `_internal\` runtime here, while this README, the release notes and all license files are kept in version control. After the build, archive the entire `RenPad` folder as `RenPad-1.2.2-windows-x64.zip` and attach that ZIP to a GitHub Release. Do not commit the generated `.exe`, `_internal\` or ZIP files to the repository.

## What is in this folder

| Item | Created by | Purpose |
|---|---|---|
| `RenPad.exe` | PyInstaller | The portable Windows application. Double-click to run. |
| `_internal\` | PyInstaller | Python, PyQt5/Qt libraries, Qt plugins, tls and other runtime files. **It must stay next to `RenPad.exe`.** This is an onedir build, not a single-file build. |
| `README.md` | Repository | This file: what the release package contains and how to rebuild it. |
| `RELEASE_NOTES.md` | Repository | Ready-to-paste description for the GitHub Releases page. |
| `LICENSE` | Repository | MIT license for RenPad's original source code, documentation, vector graphics and tests. Copyright (c) 2026 Ve1var. |
| `THIRD_PARTY_NOTICES.md` | Repository | Plain-language map of third-party components, their licenses and the redistribution obligations. |
| `SOURCE_OFFER.md` | Repository | Where to obtain the corresponding source code required by the GPL v3 terms of PyQt5. |
| `licenses\` | Repository | Full third-party license texts and notices. See `licenses\README.md` for the index. |
| `RenPad-1.2.2-windows-x64.zip` | You (or the build script with `-Zip`) | The archive to upload to GitHub Releases. It lives outside this folder, in `release\`. Never put the ZIP inside the `RenPad` folder that it contains. |

The ZIP is the only file you upload to the Releases page. It must contain a single top-level `RenPad\` folder with the executable, `_internal\` and all documentation/license files. GitHub Releases does not accept a bare folder, which is why the folder is archived first.

## Run the portable build

1. Extract `RenPad-1.2.2-windows-x64.zip` to any folder (for example, `D:\Apps\RenPad`). No installer or administrator rights are required.
2. Run `RenPad.exe`. Keep `_internal\` beside it.
3. Story data, settings and the interface language are stored in `%APPDATA%\RenPad\` (`data.json` and `settings.json`), not in the program folder.
4. The executable is not code-signed, so Windows SmartScreen may show "Windows protected your PC" on first launch. Choose **More info → Run anyway** only if you trust the source of the download.

The prepared build target is Windows x64. The archive name assumes a 64-bit Python interpreter; verify with:

```powershell
python -c "import struct; print(struct.calcsize('P') * 8, 'bit')"
```

## Rebuild the release

Requirements on the build machine: Windows, 64-bit Python 3.10+, and internet access for the first dependency install. Run from the repository root in PowerShell:

```powershell
python -m pip install -r requirements-build.txt
.\tools\build_release.ps1
```

`requirements-build.txt` installs the runtime requirement (`PyQt5`) and the pinned `PyInstaller==6.16.0`. The build script:

1. reads the current version from `renpad\__init__.py`;
2. checks that the documentation and license files listed above exist in this folder;
3. runs PyInstaller with `RenPad.spec` into the staging directory `build\pyinstaller\dist\RenPad\`;
4. replaces only the generated `release\RenPad\RenPad.exe` and `release\RenPad\_internal\`, leaving the tracked documentation and licenses intact;
5. prints the next step (archive and upload).

PyInstaller is first given a staging directory because its `--noconfirm` mode replaces its output directory. Building directly into a pre-populated release folder could delete these tracked files, so the staging step is intentional.

To create the ZIP in the same run:

```powershell
.\tools\build_release.ps1 -Zip
```

Without `-Zip`, create the archive yourself after a successful build:

```powershell
python tools\make_release_zip.py .\release\RenPad .\release\RenPad-1.2.2-windows-x64.zip
```

The helper uses Python's standard `zipfile` module and writes standard forward-slash entry names (`RenPad/...`). Windows PowerShell's `Compress-Archive` writes backslashes in entry names, which some archive tools do not read correctly, so it is not used for the release archive.

Then open **Releases → Draft a new release**, create tag `v1.2.2`, paste the contents of `RELEASE_NOTES.md` into the description, attach the ZIP as a binary asset, and publish. The source archive GitHub creates for the tag is separate from the compiled ZIP.

### Raw PyInstaller command

For debugging you can run the PyInstaller stage directly from the repository root:

```powershell
python -m PyInstaller --noconfirm --clean --distpath build\pyinstaller\dist --workpath build\pyinstaller\work RenPad.spec
```

That command writes only to the ignored `build\` directory. To stage its result manually, remove the old generated parts and copy the new ones without touching the docs:

```powershell
Remove-Item .\release\RenPad\RenPad.exe, .\release\RenPad\_internal -Recurse -Force -ErrorAction SilentlyContinue
Copy-Item .\build\pyinstaller\dist\RenPad\* .\release\RenPad -Recurse -Force
```

Use the script for normal rebuilds — it performs these steps safely and checks the result.

## Build files in the repository

| Path | Role |
|---|---|
| `RenPad.spec` | PyInstaller specification: one-dir, windowed (`console=False`), name `RenPad`, icon and Windows version resource, UPX disabled. |
| `requirements-build.txt` | Build environment: `PyQt5` from `requirements.txt` plus pinned PyInstaller. |
| `assets\renpad.ico` | Multi-size Windows application icon generated from the vector RenPad logo. |
| `assets\version_info.txt` | Windows version resource (product/file version `1.2.2.0`, author `Ve1var`). |
| `tools\build_release.ps1` | Build, staging, license check and optional ZIP step. |
| `tools\make_release_zip.py` | Creates the release ZIP with standard forward-slash paths (used by `-Zip`). |
| `build\` | Ignored staging directory for PyInstaller work files, logs and raw output. |
| `release\` | Contains this release folder and the final ZIP. Only this folder's docs/licenses are tracked; generated binaries are ignored. |

When you bump the version, update `renpad\__init__.py`, `assets\version_info.txt`, the heading in `RELEASE_NOTES.md`, and use the new version in the ZIP filename. The build script reads the version from `renpad\__init__.py` for its messages and for the optional `-Zip` filename.

## Why onedir and no UPX

- The build is **onedir** (`RenPad.exe` + `_internal\`) rather than a single-file executable. Startup is faster, and Qt libraries remain separate files that can be inspected or replaced, which fits the LGPL v3 requirements for the Qt libraries.
- UPX compression is disabled to keep the build straightforward and reduce false positives from antivirus tools.
- A debug console is disabled in the release build. For troubleshooting, temporarily build with `console=True` in `RenPad.spec` or run from source with `python main.py`.

## Licenses and source

RenPad's original materials are MIT-licensed (see `LICENSE`). The packaged application also contains third-party components, most importantly **PyQt5 under GNU GPL v3** and **Qt 5.15 libraries under GNU LGPL v3**. Distributing this binary therefore requires complying with those licenses, including providing the corresponding source and license texts. `THIRD_PARTY_NOTICES.md` lists the components and `licenses\` contains the full texts. `SOURCE_OFFER.md` explains where the source is available.

This folder is not legal advice. Before publishing, read `THIRD_PARTY_NOTICES.md` and keep `LICENSE`, `SOURCE_OFFER.md`, `THIRD_PARTY_NOTICES.md` and the whole `licenses\` directory inside every distributed ZIP.
