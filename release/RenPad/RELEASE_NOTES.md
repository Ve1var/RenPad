# RenPad 1.1.0 — Windows x64

**Portable release. Extract the ZIP, run `RenPad.exe`, and start writing branching stories for Ren’Py.**

RenPad is a local desktop editor for branching dialogues. Every message can start any number of named, colored branches; characters, messages, branches, colors and timestamps are saved automatically to `data.json`. The interface is fully bilingual (English / Russian) and can be switched with the **EN / RU** button without restarting the app.

## Highlights

- **Story branches and optional scenes (new in 1.1.0)** — choose a branch type and what happens when it ends. Both can return to the common story after the choice; optional scenes can also return the player to the choice menu. The exporter generates the complete Ren’Py flow, including the “Continue” option when it is appropriate.
- **Branching conversation editor** — add a branch after any message, nest branches, switch between branches with the buttons under the source message, and collapse open branches by clicking that message.
- **Characters** — name, Ren’Py `define` role, color (12 presets or a custom color) and one of five vector glyphs, with a live preview.
- **Messages** — selectable text, one-click copy, inline editing with `Ctrl+Enter` to save and `Esc` to cancel, timestamps and edited markers.
- **Autosave** — atomic JSON writes after every change; a confirmation is shown for each important action.
- **Branches sidebar** — all branches in one tree, with nesting guides, branch colors and message counts; click any row to jump to that branch.
- **Ren’Py export** — a preview dialog with character/branch/message counters and a `label start` option generates a ready-to-use `.rpy` with `define`, `menu`, labels and jumps. Only characters, text and working branches are exported; no backgrounds, images, audio or engine code. Service comments and the Continue choice follow the selected interface language.
- **Bilingual UI** — English and Russian; language, selected author and an unsent draft survive the switch. Starter characters and the demo story are created in the active language.
- **Portable** — no installer and no administrator rights. Story data and settings live in `%APPDATA%\RenPad\`.

## Download and run

1. Download `RenPad-1.1.0-windows-x64.zip` from the Assets section of this release.
2. Extract the archive. Keep the `RenPad` folder structure intact — `RenPad.exe` needs the `_internal\` folder next to it.
3. Run `RenPad.exe`.

The build is not code-signed. Windows SmartScreen may show "Windows protected your PC" on first launch; choose **More info → Run anyway** if you downloaded the archive from this repository.

**Requirements:** 64-bit Windows 10/11. No Python installation is required for the portable build.

## What’s new in 1.1.0

RenPad is now focused on preparing scripts for Ren’Py, and branches can properly rejoin the story:

- **Story branch** — part of the plot. After the branch ends it can:
  - continue the common story after the choice;
  - end the story.
- **Optional scene** — a side scene that can be skipped. After it ends it can:
  - return to the same choice (the menu is shown again without replaying the introductory message);
  - continue the story after the choice.
- **Automatic “Continue”** — the exporter adds a Continue menu option only when every branch at that choice is an optional scene. If at least one story branch exists, no automatic Continue is added: that branch is itself a way forward.
- **Nested branches** — an optional scene inside another branch returns to its direct parent’s continuation or choice; story and optional endings compose through the whole branch tree.
- **Branch dialog** — the type and ending are selected in the same window as the name and color. The note at the bottom of the feed shows what will happen after the current branch.
- **Ren’Py flow** — joins become explicit `jump` instructions to a shared continuation label, return-to-choice scenes jump to a dedicated menu label, and story endings use `return`. It is still pure text: no backgrounds, images or audio are exported.
- **Verified in Ren’Py** — an exported story with optional-scene returns and story-branch joins was imported into a real Ren’Py project and played through successfully.
- **82 automated tests** (storage, `.rpy` generator, localization and UI).

## Upgrading from 1.0.0

The data file format is now version **2**. A version 1 `data.json` is upgraded automatically on first load. Existing branches become **story branches that end the story**; if an old branch was meant as an optional detour, open it and switch it to **Optional scene** with the desired ending. Files saved by 1.1.0 use schema 2 and cannot be opened by RenPad 1.0.0.

## Included in the archive

`RenPad.exe`, `_internal\`, `README.md`, `RELEASE_NOTES.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `SOURCE_OFFER.md` and the `licenses\` folder with full third-party license texts. The release README describes how to rebuild the portable package.

## Data and privacy

RenPad works completely offline. It does not contain telemetry, network requests, ads, accounts or an auto-updater. Your stories are stored locally in `%APPDATA%\RenPad\data.json`; the interface language is stored in `%APPDATA%\RenPad\settings.json`. An exported `.rpy` file is written only where you choose in the save dialog.

## Licenses and source

RenPad's original code, documentation and artwork are released under the MIT License. The packaged executable also includes third-party components, notably PyQt5 (GNU GPL v3) and Qt 5.15 libraries (GNU LGPL v3); see `THIRD_PARTY_NOTICES.md` and the `licenses\` folder in the archive. The complete source code for this release is available in this GitHub repository at tag **v1.1.0**; `SOURCE_OFFER.md` explains how to obtain it.

## Known notes

- No installer: unzip and run; copy the whole folder to move the build.
- No automatic updates: download a newer release ZIP to update.
- Windows x64 build; other platforms can run from source with Python 3.10+ and PyQt5 5.15.
- Ren’Py SDK is not bundled; exported `.rpy` files are meant to be placed in a Ren’Py project’s `game\` folder.
