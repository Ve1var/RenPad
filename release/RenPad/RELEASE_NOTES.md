# RenPad 1.1.2 — Windows x64

**Portable release. Extract the ZIP, run `RenPad.exe`, and continue writing branching stories for Ren’Py.**

RenPad is a local desktop editor for branching dialogues. Every message can start any number of named, colored branches; characters, messages, branches, colors and timestamps are saved automatically to `data.json`. The interface is fully bilingual (English / Russian) and can be switched with the **EN / RU** button without restarting the app.

## What’s new in 1.1.2

- **Delete messages.** Every message now has a Delete action with a confirmation dialog. Deleting a message closes the chain: the next message in the branch is reconnected to the previous message or to the branch anchor.
- **Branches attached to a deleted message are removed with it.** The confirmation shows how many branches and messages will be removed in total, including nested branches. If the open branch was among them, RenPad switches to the parent branch.
- **The `.rpy` export now follows the branch hierarchy.** Labels are numbered and emitted in tree order: a branch is followed by its nested branches, then by the continuation of the parent branch. The final continuation label of the main branch is generated last instead of appearing before the branches.
- **Hierarchical label order.** Example: `Main → Cafe → Tea → Coffee → After cafe → Walk → Bus → End of main`, with `main_after_…` as the final label. Nested branches are now numbered according to their place in the tree, not by the time they were created.
- **Re-export `.rpy` after updating** if the generated file is already used in a Ren’Py project: branch label numbers and the order of labels may change, while the story flow stays the same.
- **90 automated tests** (storage, `.rpy` generator, localization and UI), all passing.

## Download and run

1. Download `RenPad-1.1.2-windows-x64.zip` from the Assets section of this release.
2. Extract the archive. Keep the `RenPad` folder structure intact — `RenPad.exe` needs the `_internal\` folder next to it.
3. Run `RenPad.exe`.

The build is not code-signed. Windows SmartScreen may show "Windows protected your PC" on first launch; choose **More info → Run anyway** if you downloaded the archive from this repository.

**Requirements:** 64-bit Windows 10/11. No Python installation is required for the portable build.

## From 1.1.1 and earlier

- **Story branches** — continue the common story after the choice or end the story.
- **Optional scenes** — return to the same choice or continue the story after the choice.
- **Automatic “Continue”** — added to a menu only when every branch at that choice is an optional scene.
- **Sidebar hierarchy** — nested branches are listed directly under their parent; siblings keep creation order.
- **Ren’Py export** — explicit `jump` to shared continuations, return-to-choice menu labels and `return` for story endings; no backgrounds, images or audio.
- **Bilingual interface**, autosave, character cards, message editing and a portable Windows build.

## Data compatibility

The data format is unchanged: `data.json` stays at schema **2**. Files created by 1.1.0, 1.1.1 and 1.1.2 open without migration. Deleting messages and branches is saved immediately; there is no undo for a confirmed deletion.

## Included in the archive

`RenPad.exe`, `_internal\`, `README.md`, `RELEASE_NOTES.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `SOURCE_OFFER.md` and the `licenses\` folder with full third-party license texts. The release README describes how to rebuild the portable package.

## Data and privacy

RenPad works completely offline. It does not contain telemetry, network requests, ads, accounts or an auto-updater. Your stories are stored locally in `%APPDATA%\RenPad\data.json`; the interface language is stored in `%APPDATA%\RenPad\settings.json`. An exported `.rpy` file is written only where you choose in the save dialog.

## Licenses and source

RenPad's original code, documentation and artwork are released under the MIT License. The packaged executable also includes third-party components, notably PyQt5 (GNU GPL v3) and Qt 5.15 libraries (GNU LGPL v3); see `THIRD_PARTY_NOTICES.md` and the `licenses\` folder in the archive. The complete source code for this release is available in this GitHub repository at tag **v1.1.2**; `SOURCE_OFFER.md` explains how to obtain it.

## Known notes

- No installer: unzip and run; copy the whole folder to move the build.
- No automatic updates: download a newer release ZIP to update.
- Windows x64 build; other platforms can run from source with Python 3.10+ and PyQt5 5.15.
- Ren’Py SDK is not bundled; exported `.rpy` files are meant to be placed in a Ren’Py project’s `game\` folder.
