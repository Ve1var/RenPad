# Third-party notices for RenPad 1.1.0

This file accompanies the portable Windows build in this release folder. It lists
the third-party components included in the packaged application, the license
under which each component is distributed, and where the full license text is
kept. It is a summary for convenience and is not legal advice.

## RenPad's own materials

RenPad's original source code, documentation, interface graphics, tests and
build files are licensed under the **MIT License**, Copyright (c) 2026 Ve1var.
The full text is in [`LICENSE`](LICENSE) at the root of the release folder.

## Components included in the packaged build

| Component | Version | Provider | License | Full text / notice |
|---|---|---|---|---|
| RenPad (original materials) | 1.1.0 | Ve1var | MIT | `LICENSE` |
| PyQt5 | 5.15.11 | Riverbank Computing Limited | GNU GPL v3 (or a commercial license from Riverbank); this release uses it under GPL v3 | `licenses/PyQt5-NOTICE.txt`, `licenses/GPL-3.0.txt` |
| PyQt5-Qt5 (Qt libraries) | 5.15.2 | The Qt Company and Qt contributors | Primarily GNU LGPL v3; some parts under GPL v3 or other licenses | `licenses/Qt-5.15-NOTICE.txt`, `licenses/Qt-5.15-LICENSE.txt`, `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt` |
| PyQt5-sip | 12.20.1 | Riverbank Computing Limited | BSD 2-Clause | `licenses/PyQt5-sip-BSD-2-Clause.txt` |
| Python | 3.12.8 | Python Software Foundation and contributors | Python Software Foundation License Version 2, plus bundled third-party licenses | `licenses/Python-3.12-LICENSE.txt` |
| PyInstaller bootloader | 6.16.0 | PyInstaller Development Team | GNU GPL v2 or later, with the PyInstaller bootloader exception | `licenses/PyInstaller-6.16-COPYING.txt` |
| Microsoft Visual C++ runtime libraries (for example `vcruntime140.dll`, `msvcp140.dll`, `concrt140.dll`) | bundled with Python/Qt | Microsoft Corporation | Microsoft license terms for redistributable files | `licenses/Microsoft-VC-Runtime-NOTICE.txt` |

`RenPad.exe` is a PyInstaller `onedir` build. The `_internal\` folder contains
the Python interpreter, the PyQt5 extension modules, the Qt 5.15 libraries, Qt
plugins and the runtime files listed above. Qt's own license bundle notes that
Qt also contains third-party components under other open-source licenses; see
[Qt Third-Party Licenses](#qt-third-party-components) below.

## GNU GPL v3 and the combined application

PyQt5 is used in this release under **GNU GPL v3**. The packaged application is
therefore distributed subject to the GPL v3 requirements for the combined work,
which include:

- shipping the full GPL v3 license text (`licenses/GPL-3.0.txt`) and the
  applicable copyright notices;
- making the **corresponding source code** available to recipients. For this
  release it is the RenPad source tree at tag `v1.1.0` (including `main.py`,
  `renpad\`, the build files, tests and the scripts used to prepare the release);
  see [`SOURCE_OFFER.md`](SOURCE_OFFER.md);
- not imposing additional restrictions on recipients' GPL v3 rights, and
  passing on the license notices with any further distribution of the binary.

RenPad's original files remain available under the MIT License, which is
compatible with GPL v3. The GPL v3 obligations arise from distributing the
combined application that includes PyQt5; they do not change the license of
RenPad's original source files.

## GNU LGPL v3 and the Qt libraries

The Qt 5.15 libraries bundled by `PyQt5-Qt5` are distributed under **GNU LGPL
v3** (some Qt parts are under GPL v3 or other licenses; see
`licenses/Qt-5.15-LICENSE.txt`). The build keeps `Qt5*.dll` and the Qt plugins
as separate files inside `_internal\`, so recipients can inspect and replace
the Qt libraries. The release includes the LGPL v3 text, the GPL v3 text and the
Qt license bundle. When redistributing the build, keep the `_internal\` folder
intact and do not remove or alter the license files.

## Qt third-party components

Qt incorporates third-party code released under specific licenses from the
original authors. The official Qt 5.15 list is available at:

<https://doc.qt.io/qt-5/licenses-used-in-qt.html>

(the Qt 5.15 archive serves this page at
<https://doc.qt.io/archives/qt-5.15/licenses-used-in-qt.html>).

The Qt license bundle shipped in `licenses/Qt-5.15-LICENSE.txt` also refers
recipients to Qt's documentation for the third-party license statements. Those
per-component texts are not collected in this folder. Before publishing, check
the Qt list for the modules and plugins actually present in `_internal\` and
retain the relevant notices. This is not legal advice.

## Microsoft Visual C++ runtime

The Qt and Python runtime bring in Microsoft Visual C++ runtime DLLs such as
`vcruntime140.dll`, `vcruntime140_1.dll`, `msvcp140.dll`, `msvcp140_1.dll`,
`msvcp140_2.dll` and `concrt140.dll`. These are redistributable Microsoft
files and remain under Microsoft's license terms, not under an open-source
license. See `licenses/Microsoft-VC-Runtime-NOTICE.txt`.

## Notes

- The application does not bundle the **Ren'Py** engine. Exported `.rpy` files
  contain the user's story text and Ren'Py instructions only.
- This document is a summary provided for convenience. It is not legal advice
  and does not replace the full license texts in `licenses\`.
- Keep this file, `LICENSE`, `SOURCE_OFFER.md` and the whole `licenses\`
  directory in every copy of the distributed ZIP.
