**English** | [Русский — README_RU.md](README_RU.md)

# RenPad

**Author:** Ve1var  
**Version:** 1.2.2  
**Repository:** [github.com/Ve1var/RenPad](https://github.com/Ve1var/RenPad)  
**Downloads:** [GitHub Releases](https://github.com/Ve1var/RenPad/releases)

RenPad is a local desktop editor for branching dialogue and a Ren’Py `.rpy` exporter. Any message can start named, colored branches; characters can have roles, relationship levels and branch conditions. Every change is saved automatically to `data.json`. The interface is fully bilingual (English / Russian), has light and dark themes and uses vector graphics throughout.

![RenPad main window, light theme: branch tree, dialogue feed, composer and relationship panel](docs/screenshots/en/main-light.png)

## Contents

- [Installation](#installation)
- [Highlights](#highlights)
- [Working with the story](#working-with-the-story)
- [Warnings and validation](#warnings-and-validation)
- [Ren’Py export](#renpy-export)
- [Data and settings](#data-and-settings)
- [Development](#development)
- [Screenshots](#screenshots)
- [Licenses](#licenses)

## Installation

Ready builds are published on the [GitHub Releases page](https://github.com/Ve1var/RenPad/releases). You can use the portable Windows build or run RenPad from source.

| Option | Requirements | What to do |
|---|---|---|
| Portable Windows build | 64-bit Windows 10/11 | Open [GitHub Releases](https://github.com/Ve1var/RenPad/releases), download `RenPad-1.2.2-windows-x64.zip`, extract it and run `RenPad.exe`. Keep `_internal\` next to the executable. |
| From source | Python 3.10+ and PyQt5 | Clone the [repository](https://github.com/Ve1var/RenPad), install [requirements.txt](requirements.txt) and run `python main.py`. |

```powershell
git clone https://github.com/Ve1var/RenPad.git
cd RenPad
python -m pip install -r requirements.txt
python main.py
```

On Windows, `run.bat` starts the same source entry point. There is no installer, no administrator requirement and no automatic updater. The portable executable is not code-signed, so Windows SmartScreen may show a warning on first launch.

## Highlights

- **Branch any message.** Create as many named, colored branches as needed. Branches can be nested and can be **story branches** or **optional scenes** with different endings.
- **Keep several branches open.** The feed follows the complete route through the tree, including the remaining messages of parent branches after a join. Open branches are kept when the story tree can still reach them.
- **Characters with roles.** A character can be an ordinary character, the single main hero or a story character with a maximum trust level from 1 to 99.
- **Relationship effects and conditions.** Add points to messages and require minimum trust levels for branches. Effects use the generated maximum variable, and the relationship panel follows the displayed route.
- **Actionable warnings.** Unreachable messages and requirements above a character’s maximum are reported without blocking editing. Editor warnings link to the first hidden message or to the character’s maximum field.
- **Ren’Py export.** Generate separate story and relationships `.rpy` files, including character defines, dialogue, menus, conditions, jumps and an optional `label start`.
- **Local autosave.** The story lives in one schema-3 `data.json` file, written atomically after every change. Language and theme preferences live in `settings.json`.
- **Two color themes.** The sun/moon button toggles the paper-light and dark-green themes without losing the current branch, selection or draft.

## Working with the story

### Main window

The main window is divided into five working areas:

- **Left:** all branches as a tree. Indentation and connector lines show nesting, and the number on the right is the message count. Clicking a row only scrolls the feed to that branch’s place on the open route (or to the nearest visible parent or root message when the branch is closed); it does not open, close or change branches. A gold warning triangle marks a branch with hidden messages or an over-limit requirement.
- **Header:** the current branch, branch settings, theme and language buttons, the Characters button and Import into Ren’Py.
- **Center:** the chronological route of the open branches. Each continuous piece of a branch has its own colored frame and an exit note such as “The story continues in …” or “Ends the story”. A branching message shows one button per branch; the active one is filled, the others are tinted. Clicking a branch button opens that branch, clicking it again collapses it, and clicking another option at the same anchor replaces it.
- **Bottom:** the composer. Choose the author in “On behalf of”, type the message and press `Enter` to send; `Shift+Enter` adds a new line.
- **Right:** the relationship panel. It appears when at least one story character exists and shows trust values for the displayed route. Expand a character to see the source messages of each contribution.

Click a message card to select it. Selection reveals a plus button for message commands and, when story characters exist, a round heart button that opens relationship effects. The card’s “Copy”, “Edit” and “Delete” actions apply to that message. Deleting a message reconnects the following message in its branch, removes branches attached to the deleted message and asks for confirmation with the counts.

The name-prompt command is separate from relationship effects. It adds a red “Player name input” block after the message; the exported script places `renpy.input` at exactly that point. The main hero’s name in RenPad remains a placeholder.

### Characters

Open **Characters** from the header or sidebar. The window lists every character and shows a live preview on the right.

- **Character type:**
  - **Character** — an ordinary speaking role, narrator or background character.
  - **Main hero** — the player’s character. In the editor the name is only a placeholder; in the exported game the player can enter the real name at the marked message.
  - **Story character** — a character with a maximum trust level from 1 to 99. Message effects and branch conditions use this value.
- **Role/caption.** The role is the Latin identifier used as the stable part of the generated define. It may contain Latin letters, digits and `_`, must start with a letter or `_`, must be unique case-insensitively and must not be a Python/Ren’Py reserved name. Names beginning with `renpad_` are reserved for generated code.
- **Generated names.** A character role creates `renpad_char_<role>`, for example `renpad_char_yuki`. The character’s display name is written into `Character("…")` and is not part of the identifier. The card and preview show the generated define.
- **Deleting a character** keeps their messages and the saved author snapshot. Deleting a story character also removes that character’s message effects and branch conditions; deleting the main hero removes name prompts. Only one main hero is allowed.

If a story character’s maximum is lowered below an existing branch threshold, the threshold stays unchanged. RenPad shows a warning and highlights the maximum field; it does not silently rewrite the condition. Message effect amounts are still capped by the new maximum.

### Messages, branches and relationships

Branches are created from a message with **Branch**. The branch dialog controls the name, color, type, ending and availability conditions.

| Kind | Ending | Exported behavior |
|---|---|---|
| Story branch | Continue the common story (`join`) | Continues the parent branch after the choice. |
| Story branch | End the story (`end`) | Ends the current path with `return`. |
| Optional scene | Return to this choice (`choice`) | Jumps back to the choice menu. |
| Optional scene | Continue the story after the choice (`join`) | Continues the parent branch after the choice. |

A branch availability condition is a minimum trust value for one or more story characters. All checked conditions must be met. The exporter writes a normal Ren’Py condition such as `"Café" if renpad_trust_yuki >= 2`. When the menu contains real conditions, the script enables `config.menu_include_disabled = True`, so unmet choices remain visible as disabled buttons.

The exporter adds **Continue** automatically when every branch at a choice is an optional scene. If every story branch at a choice is conditional, it adds a conditional fallback so the player is not stuck when all branches are unavailable. The `return` immediately after a generated menu remains as a safety fallback for a skipped menu.

Relationship effects are positive additions attached to messages. They are applied after the line and before a menu attached to that message. The maximum is enforced by the generated `renpad_trust_<role>_max` variable. The right panel counts only the route shown in the editor; sources outside it are listed separately as branch-colored links. Clicking a source opens the required branch and selects the contributing message.

Several branches at different anchors can stay open at once. A branch ending in `end` or `choice` closes later branches that become unreachable. At the same anchor, a new branch replaces the previous one and closes its nested branches. RenPad keeps the open set on one reachable chronology while preserving earlier compatible branches.

### Warnings and validation

RenPad runs two non-blocking checks over the generated story. Both appear in the editor and in the Ren’Py export dialog; neither blocks saving.

- **Hidden messages.** If all branches after a message end the story or return to a choice, the parent continuation and everything after it cannot be reached. The warning names the hidden messages and branches. Relationship conditions are treated optimistically, automatic Continue options are counted, and joins inside branches are followed recursively. Each hidden-message warning is a link: clicking it opens the required branch chain, closes other open branches, and selects the first hidden message. A gold triangle on a branch with hidden messages opens that target as well. The `return` after a generated menu is intentional protection and is not removed.
- **Requirements above the maximum.** A branch with `minimum > maximum` can never be selected in a new playthrough, because trust never rises above the character’s maximum. The branch dialog highlights the offending field and still allows saving. The editor warning groups requirements by character and branch; clicking it opens the Characters window with that character selected, focuses the maximum field and highlights it in red with an explanation. A gold triangle on a branch with an over-limit requirement opens the same character card from the sidebar. A threshold equal to the maximum is valid. Lowering a maximum preserves branch conditions instead of silently lowering them.

## Ren’Py export

Click **Import into Ren’Py** in the header. The dialog previews both generated files, shows character, branch and message counts and lets you choose which files to export and whether to add `label start`.

### Generated script

The story file contains:

- character defines in the reserved form `define renpad_char_<role> = Character("…", who_color="#…")`;
- a dynamic `default renpad_player_name = "…"` and `renpy.input` command when a main hero and name prompt exist;
- dialogue lines, `menu` blocks, `if` conditions, `jump`, `return`, `pass`, labels and the optional `label start`;
- relationship updates using the generated maximum variable, for example:

```renpy
$ renpad_trust_yuki = min(renpad_trust_yuki_max, renpad_trust_yuki + 1)
```

Labels are prefixed with `renpad_`: the root is `renpad_root`, branch labels are numbered in depth-first tree order, and menu continuations look like `renpad_root_after_2`. All generated identifiers live in the reserved `renpad_` namespace: `renpad_char_<role>`, `renpad_trust_<role>`, `renpad_player_name` and labels such as `renpad_root`. This keeps generated code separate from a user’s Ren’Py project.

For an existing project, leave **Add label start** unchecked and call the story from your own script with `jump renpad_root` or `call renpad_root`.

The export contains text, branches, characters, relationships and conditions only. It does not contain backgrounds, sprites, images, audio, custom Ren’Py screens, fonts or decorative app styling. The generated script uses standard Ren’Py widgets. Ren’Py 7.1.2 or newer is required only for disabled relationship-gated menu choices.

### Story and relationships files

The two file checkboxes select:

- **Story** — `renpad_story.rpy` by default, or the name you choose. It contains character defines, dialogue, branches, effects, conditions, the optional hero name input and `label start`.
- **Characters and relationships** — `renpad_relationships.rpy` by default. It contains `default renpad_trust_<role> = 0` and `define renpad_trust_<role>_max = N` for each story character.

If the story uses real relationship effects or conditions, the relationships file is required. Its checkbox is automatically checked and locked, the dialog explains why, and both files are saved. The story header also contains a comment saying that the relationships file must be imported too. A story with no trust references can still be exported alone. The relationships file can also be exported by itself to update defaults and maximums without rewriting the story.

When both files are selected, RenPad asks for the story path first and then opens a second dialog, **Save the relationships file**, prefilled with the derived path (`_story.rpy` becomes `_relationships.rpy`). You can rename the file or choose another folder. Cancelling the second dialog aborts the whole export; the relationships path must differ from the story path. Files are written atomically as UTF-8 without leaving `.tmp` files.

### Errors, warnings and re-import

- Invalid or duplicate character roles disable the save button. The dialog explains the problem and offers **Fix characters**.
- Hidden-message and over-limit warnings are listed in the dialog but do not block export.
- Generated labels are unaffected by branch color, language or display-name changes.

Before importing changed scripts into a Ren’Py project, delete the old RenPad-generated story and relationships `.rpy` files from that project, then import both new files. Leaving old and new imports side by side can cause duplicate labels, variables and character definitions. This warning applies only to RenPad’s imported script files, not to the rest of your project.

The same rule is especially important for v1.2.2: generated character definitions changed from `<role>` to `renpad_char_<role>`. If your own scripts referenced `kit` or `yuki` directly, use `renpad_char_kit` and `renpad_char_yuki` after re-export. Generated labels such as `renpad_root` are unchanged.

## Data and settings

On Windows, RenPad stores `data.json` and `settings.json` in `%APPDATA%\RenPad\`. On macOS the folder is `~/Library/Application Support/RenPad/`; on Linux it is `$XDG_DATA_HOME/renpad` or `~/.local/share/renpad`.

`data.json` uses schema version 3 and stores:

- **characters** with name, role, color, glyph, kind and optional `max_trust`;
- **branches** with name, color, parent branch, anchor message, kind, ending and conditions;
- **messages** with branch, parent message, author snapshot, text, timestamps, effects and the player-name-prompt flag.

Role and kind determine the generated Ren’Py identifiers. Old schema 1/2 files are migrated automatically; an interim schema 4 draft is loaded as schema 3 after ignoring its obsolete visibility flag. Saves are atomic: RenPad writes a temporary file, fsyncs it and replaces the data file. If the JSON is corrupt, it is backed up as `data.corrupt-YYYYMMDD-HHMMSS.json`, a new workspace starts and the app shows a notice.

`settings.json` stores the interface `language` and `theme` and preserves other keys. Use `--data-dir DIR` or the `RENPAD_DATA_DIR` environment variable for another project folder. `--demo` uses a separate `demo` subfolder and fills it with the built-in demo story on first run; `--version` prints the version. The app works offline and has no telemetry, network requests, accounts or auto-updater.

## Development

Requirements: Python 3.10+, PyQt5 5.15, Windows for the portable build. PyQt5 is the only runtime dependency.

Run the tests:

```powershell
python -m unittest discover -s tests
```

There are 145 tests: 36 storage, 36 `.rpy` generator, 9 localization, 60 UI and 4 relationship-state tests. They cover schema migration, character and branch validation, reserved define names, trust effects and conditions, warning navigation, root-level UI behavior, export files, atomic writes, bilingual strings and checking that refreshing cards does not create transient top-level windows.

The v1.2.2 portable build was assembled with PyInstaller 6.16.0 and smoke-tested: the executable reports version 1.2.2, starts with a clean data folder and creates schema-3 data. The ZIP contains 185 files under one `RenPad/` directory. The two-file import into Ren’Py was checked manually in v1.2.1; the new v1.2.2 naming, warning and navigation changes are covered by automated tests and preview checks. The Ren’Py CLI/SDK is not required by the test suite.

Build the portable release and ZIP:

```powershell
.\tools\build_release.ps1 -Zip
```

See [release/RenPad/README.md](release/RenPad/README.md) for the full packaging and publishing procedure. To regenerate the gallery, run `python tools/make_screenshots.py`; the gallery story is defined in [tools/screenshot_story.py](tools/screenshot_story.py).

### Project structure

| Path | Purpose |
|---|---|
| `renpad/storage.py` | Characters, branches, messages, schema validation, atomic saving and recovery. |
| `renpad/demo.py` | Built-in demo story for `--demo`. |
| `renpad/main_window.py` | Main window, branch navigation, warning targets and theme/language rebuilding. |
| `renpad/dialogs.py` | Character, branch, relationship-effect and confirmation dialogs. |
| `renpad/rpy_export.py` | Pure-Python `.rpy` generator and issue detection. |
| `renpad/rpy_dialog.py` | Export preview, file selection and save dialogs. |
| `renpad/chat.py` | Dialogue feed, route frames, message cards and branch transitions. |
| `renpad/widgets.py` | Vector avatars, cards, numeric fields, branch buttons, tooltips and toast. |
| `renpad/sidebar.py` | Branch tree, warning markers, header controls and status. |
| `renpad/composer.py`, `renpad/relationship_panel.py` | Message composer and relationship panel. |
| `renpad/relationships.py` | Relationship calculation for the displayed route and its sources. |
| `renpad/theme.py`, `renpad/icons.py`, `renpad/i18n.py` | Light/dark styles, SVG icons, English/Russian strings and settings. |
| `tools/screenshot_story.py`, `tools/make_screenshots.py` | Curated gallery story and screenshot generator. |
| `tools/build_release.ps1`, `tools/make_release_zip.py` | Portable build staging and ZIP creation. |
| `tests/` | Unit and offscreen UI tests. |
| `docs/screenshots/` | Generated English and Russian screenshot sets. |

## Screenshots

The gallery uses the curated mini-story **An Evening Together** about Kit and his girlfriend Yuki, based on the author’s chat and kept separate from the built-in `--demo` workspace. Click an image to open it at full size.

### Main window

| Light | Dark |
|---|---|
| [![Main window, light theme](docs/screenshots/en/main-light.png)](docs/screenshots/en/main-light.png) | [![Main window, dark theme](docs/screenshots/en/main-dark.png)](docs/screenshots/en/main-dark.png) |

### Characters

| Main hero card | New character form |
|---|---|
| [![Character card for Kit, marked as the main hero](docs/screenshots/en/characters-kit-light.png)](docs/screenshots/en/characters-kit-light.png) | [![New character form in the dark theme](docs/screenshots/en/character-new-dark.png)](docs/screenshots/en/character-new-dark.png) |

### Branches and warnings

| Branch settings | Branch warning |
|---|---|
| [![Branch settings with a trust condition](docs/screenshots/en/branch-settings-light.png)](docs/screenshots/en/branch-settings-light.png) | [![Branch warning for a condition above the maximum](docs/screenshots/en/branch-warning-light.png)](docs/screenshots/en/branch-warning-light.png) |
| **Warning banner and sidebar markers** | **Maximum warning in the character window** |
| [![Warning banner with hidden messages and over-limit requirements](docs/screenshots/en/warnings-light.png)](docs/screenshots/en/warnings-light.png) | [![Character maximum highlighted in red with an explanation](docs/screenshots/en/character-max-warning-light.png)](docs/screenshots/en/character-max-warning-light.png) |

### Relationships and export

| Relationship effects | Export dialog, light theme |
|---|---|
| [![Relationship effects for one message](docs/screenshots/en/relationships-light.png)](docs/screenshots/en/relationships-light.png) | [![Ren’Py export dialog in the light theme](docs/screenshots/en/export-light.png)](docs/screenshots/en/export-light.png) |

![Ren’Py export dialog in the dark theme](docs/screenshots/en/export-dark.png)

## Licenses

RenPad’s original code, documentation, tests, vector graphics and screenshots are released under the **MIT License**; see [LICENSE](LICENSE).

The packaged Windows build also includes third-party components, notably PyQt5 (GNU GPL v3 or a commercial license), Qt 5.15 libraries (GNU LGPL v3), Python, PyInstaller and runtime libraries. See [THIRD_PARTY_NOTICES.md](release/RenPad/THIRD_PARTY_NOTICES.md), the [licenses folder](release/RenPad/licenses/), and [SOURCE_OFFER.md](release/RenPad/SOURCE_OFFER.md) for the complete corresponding-source offer.
