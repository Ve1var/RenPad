# RenPad 1.2.0 — Windows x64

**Portable release. Extract the ZIP, run `RenPad.exe`, and continue writing branching stories for Ren’Py.**

RenPad is a local desktop editor for branching dialogues. Every message can start any number of named, colored branches; characters, messages, branches, relationships and timestamps are saved automatically to `data.json`. The interface is fully bilingual (English / Russian) and can be switched with the **EN / RU** button without restarting the app.

## What’s new in 1.2.0

### Characters and relationships

- **Three character types** — ordinary character, main hero and story character. A story character has a maximum relationship level from 1 to 99; there can be only one main hero.
- **Relationship effects** are attached to messages. Each effect adds positive points after the line is shown and before any menu attached to that message, capped by the character’s maximum.
- **Every effect is visible on the message card** — a small caption in the upper-right corner, for example `Yuki +1` or `Yuki +1 · Kit +2`, colored by character and readable by screen readers.
- **The heart dialog is now relationships-only.** The player-name prompt moved to a separate message command.
- **The right-hand relationship panel** appears when story characters exist. It shows each character’s avatar, numeric value such as `0 / 7`, a progress bar and clickable source links colored by branch. Contributions outside the open route are listed separately, and the panel follows the route shown in the editor.
- **Chronological route in the feed.** After the note “The story continues in …” the remaining messages of the parent branch are shown, then the parent’s own note and its parent’s continuation, up to the root. Earlier messages are never hidden.
- **Branch-colored frames** group every continuous piece of a branch: Cafe messages in a brown frame, Tea messages in a yellow frame, and the remaining Cafe messages get their own Cafe-colored frame when the route returns.

### Branches and navigation

- **Availability conditions.** A branch can require minimum relationship levels from one or more story characters. In the `.rpy` menu this becomes a normal `if` condition. Unmet choices remain visible as greyed-out, disabled buttons so the player can see that the option exists but cannot select it. The generated story enables this through `define config.menu_include_disabled = True` (a standard Ren’Py setting available since 7.1.2).
- **Collapsing branches.** Clicking the active branch button collapses that branch; clicking it again opens it. Clicking another branch button switches branches. Clicking the branching message itself still collapses its open branches.
- **Sidebar navigation.** Clicking a branch in the left sidebar jumps to that branch’s anchor message (or the first root message for the main branch), not to the end of the story.
- **Branch exit notes** still explain whether the branch returns to a choice, continues in its parent or ends the story.

### Message commands

- Select a message: a small **plus button in a square** appears directly below it. The command menu currently contains **“Ask for the player’s name after this message”**.
- Enabling the command inserts a red oval **“Player name input”** block after the message; the × button on the block removes it. Saving relationship effects does not reset this command.
- A **main hero** has a dynamic display name. The exported script uses `renpad_player_name` and, when the command is placed, calls `renpy.input` at that message.

### Export and import

- The import window now has two matching rounded preview buttons for **Story** and **Characters and relationships**, and two file checkboxes. The story file and the optional relationships file are generated independently and written atomically.
- Relationship variables live in the separate relationships file: `default renpad_trust_<role> = 0` and `define renpad_trust_<role>_max = N`.
- If relationship effects or conditions are used and the story is exported without the relationships file, the dialog shows a warning.
- Conditions on branches and message effects are exported as readable Ren’Py code; conditional menu choices stay visible but disabled when the player does not have enough relationship points.
- The numeric fields for maximum trust, message effects and branch conditions now have clear vector up/down buttons on every system.

### Data format

- `data.json` now uses **schema 3**. Files written by RenPad 1.0.x and 1.1.x (schema 1 or 2) are migrated automatically on first load: characters become ordinary characters without trust, branches keep their old ending, and messages receive no effects or name prompt.
- Files saved by RenPad 1.2.0 use schema 3 and **cannot be opened by released RenPad 1.1.2 or older**. Back up `%APPDATA%\RenPad\data.json` before trying the new build.
- An intermediate preview build briefly wrote schema 4 with a branch-visibility flag. RenPad 1.2.0 accepts those files too: the removed flag is ignored and the file is saved as schema 3.

## Quality

- **121 automated tests** pass: 33 storage, 30 `.rpy` generator, 9 localization, 46 UI and 3 relationship-state tests.
- Coverage includes schema migration, character types, trust clamping, chronological routes, branch frames, relationship badges, the command menu, disabled menu choices, export files, atomic writing, and English/Russian interface text.
- Generated scripts are checked at text level and in previews. The Ren’Py SDK is not bundled and the new relationship features have not been manually played through in a Ren’Py project in this release environment.

## Download and run

1. Download `RenPad-1.2.0-windows-x64.zip` from the Assets section of this release.
2. Extract the archive. Keep the `RenPad` folder structure intact — `RenPad.exe` needs the `_internal\` folder next to it.
3. Run `RenPad.exe`.

The build is not code-signed. Windows SmartScreen may show “Windows protected your PC” on first launch; choose **More info → Run anyway** if you downloaded the archive from this repository.

**Requirements:** 64-bit Windows 10/11. No Python installation is required for the portable build. Ren’Py 7.1.2 or newer is required only if you use disabled relationship-gated menu choices in an exported script.

## Included in the archive

`RenPad.exe`, `_internal\`, `README.md`, `RELEASE_NOTES.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `SOURCE_OFFER.md` and the `licenses\` folder with full third-party license texts. The release README describes how to rebuild the portable package.

## Data and privacy

RenPad works completely offline. It does not contain telemetry, network requests, ads, accounts or an auto-updater. Your stories are stored locally in `%APPDATA%\RenPad\data.json`; the interface language is stored in `%APPDATA%\RenPad\settings.json`. An exported `.rpy` file is written only where you choose in the save dialog.

## Licenses and source

RenPad’s original code, documentation and artwork are released under the MIT License. The packaged executable also includes third-party components, notably PyQt5 (GNU GPL v3) and Qt 5.15 libraries (GNU LGPL v3); see `THIRD_PARTY_NOTICES.md` and the `licenses\` folder in the archive. The complete source code for this release is available in this GitHub repository at tag **v1.2.0**; `SOURCE_OFFER.md` explains how to obtain it.

## Known notes

- No installer: unzip and run; copy the whole folder to move the build.
- No automatic updates: download a newer release ZIP to update.
- Windows x64 build; other platforms can run from source with Python 3.10+ and PyQt5 5.15.
- Ren’Py SDK is not bundled; exported `.rpy` files are meant to be placed in a Ren’Py project’s `game\` folder.
