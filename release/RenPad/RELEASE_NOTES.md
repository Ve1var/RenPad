# RenPad 1.1.1 — Windows x64

**Hotfix for RenPad 1.1.0. Portable release: extract the ZIP, run `RenPad.exe`, and continue writing branching stories for Ren’Py.**

RenPad is a local desktop editor for branching dialogues. Every message can start any number of named, colored branches; characters, messages, branches, colors and timestamps are saved automatically to `data.json`. The interface is fully bilingual (English / Russian) and can be switched with the **EN / RU** button without restarting the app.

## Fixed in 1.1.1

- **Sidebar branch order.** Nested branches are now shown directly under their parent, not at the bottom of the list under unrelated branches.
- The list is built as a depth-first tree: parent → its nested branches (and their children) → the next sibling.
- Sibling branches keep their creation order within each level.
- Example: if **Cafe** is an optional scene with nested **Tea** and **Coffee** branches, the sidebar shows `Main branch → Cafe → Tea, Coffee → walk → bus` even when Tea and Coffee were created later than the walk/bus branches.
- Indentation and guide lines continue to show the nesting depth.
- **No data format changes.** Files from 1.1.0 and 1.1.1 use schema 2; existing data is read without migration and the Ren’Py export is unchanged.

## Download and run

1. Download `RenPad-1.1.1-windows-x64.zip` from the Assets section of this release.
2. Extract the archive. Keep the `RenPad` folder structure intact — `RenPad.exe` needs the `_internal\` folder next to it.
3. Run `RenPad.exe`.

The build is not code-signed. Windows SmartScreen may show "Windows protected your PC" on first launch; choose **More info → Run anyway** if you downloaded the archive from this repository.

**Requirements:** 64-bit Windows 10/11. No Python installation is required for the portable build.

## What is included from 1.1.0

- **Story branches** — continue the common story after the choice or end the story.
- **Optional scenes** — return to the same choice or continue the story after the choice.
- **Automatic “Continue”** — added to a menu only when every branch at that choice is an optional scene.
- **Nested branches** — optional scenes and story joins compose through the whole branch tree.
- **Ren’Py export** — explicit `jump` to shared continuations, return-to-choice menu labels and `return` for story endings; no backgrounds, images or audio.
- **Bilingual interface**, autosave, character cards, message editing and a portable Windows build.
- **84 automated tests** (storage, `.rpy` generator, localization and UI), all passing.

## Included in the archive

`RenPad.exe`, `_internal\`, `README.md`, `RELEASE_NOTES.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `SOURCE_OFFER.md` and the `licenses\` folder with full third-party license texts. The release README describes how to rebuild the portable package.

## Data and privacy

RenPad works completely offline. It does not contain telemetry, network requests, ads, accounts or an auto-updater. Your stories are stored locally in `%APPDATA%\RenPad\data.json`; the interface language is stored in `%APPDATA%\RenPad\settings.json`. An exported `.rpy` file is written only where you choose in the save dialog.

## Licenses and source

RenPad's original code, documentation and artwork are released under the MIT License. The packaged executable also includes third-party components, notably PyQt5 (GNU GPL v3) and Qt 5.15 libraries (GNU LGPL v3); see `THIRD_PARTY_NOTICES.md` and the `licenses\` folder in the archive. The complete source code for this release is available in this GitHub repository at tag **v1.1.1**; `SOURCE_OFFER.md` explains how to obtain it.

## Known notes

- No installer: unzip and run; copy the whole folder to move the build.
- No automatic updates: download a newer release ZIP to update.
- Windows x64 build; other platforms can run from source with Python 3.10+ and PyQt5 5.15.
- Ren’Py SDK is not bundled; exported `.rpy` files are meant to be placed in a Ren’Py project’s `game\` folder.
