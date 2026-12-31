**English** | [Русский — README_RU.md](README_RU.md)

# RenPad

**Author:** Ve1var

**Version:** 1.2.1

RenPad is a local desktop application for conversations that can grow in several directions. Any message can start a new branch with its own name and color. Characters, messages, branches and colors live together in a single `data.json` file and are saved automatically after every action.

The story can also be imported into **Ren’Py**: the **“Import into Ren’Py”** button generates a `.rpy` script with characters, dialogue lines, `menu` blocks, labels and jumps. Only text and working branches are exported — no backgrounds, images or sound.

The app is written in Python with a PyQt5 interface. The interface is fully bilingual — English and Russian — and the language can be switched at any time with the **EN / RU** button in the header. Every interface element is vector-based: icons are built from SVG paths, while avatars, the logo, branch connectors, the background and empty states are drawn with `QPainter`. No raster assets are used in the interface.

![The main RenPad window: three branches after a message and the branch tree on the left](docs/screenshots/en/main.png)

## Table of Contents

- [Features](#features)
- [Quick Start](#quick-start)
- [Usage](#usage)
  - [Language](#language)
  - [Characters](#characters)
  - [Messages](#messages)
  - [Relationships](#relationships)
  - [Branches](#branches)
- [Import into Ren’Py (.rpy)](#import-into-renpy-rpy)
- [Data Storage](#data-storage)
- [Vector Graphics](#vector-graphics)
- [Project Structure](#project-structure)
- [Tests](#tests)
  - [Verified](#verified)
- [Licenses](#licenses)
- [Screenshots](#screenshots)

## Features

1. **Message input and author selection.** At the bottom of the window there is a message field, a “Send” button and an “On behalf of” drop-down with character avatars. `Enter` sends the message; `Shift+Enter` inserts a new line.
2. **Separate character window.** The “Characters” button in the header or on the sidebar opens a separate window. Each character has a type — ordinary character, **main hero** or **story character** — a name, a role/caption, a color (12 presets or any custom color from the system color picker) and one of five vector glyphs. A live preview shows how the character will look in the conversation. **The role/caption is the Ren’Py `define` name:** Latin letters, digits and `_` only, starting with a letter or `_`; it is required and unique among all characters, case-insensitively. A story character also has a maximum trust level, used by message effects and branch conditions.
3. **Message feed.** A vertical scrollable feed of branch-coloured frames with message cards: a colored avatar, name, role, time, a small relationship-effect caption and a colored accent bar. Branch headings in the top bar and the left list are tinted from the branch color while preserving contrast. Message text can be selected and copied with the mouse, and the “Copy” button copies the whole message. The “Edit” button opens an inline editor. The “Delete” button removes the message after confirmation. Clicking a message selects it, shows a small plus button for message commands and reveals a round heart button that opens relationship effects.
4. **Autosave.** Every sent message is immediately written to `data.json` together with its text, author, author name, role (the `define` name), color, glyph, timestamp, branch and parent message. Edits, branch renames and character changes are saved immediately as well.
5. **Branches after any chosen message.** Every message has a “Branch” button that opens a dialog for the branch name, color, type, ending and availability conditions. A branch can be a **story branch** (it continues the common story or ends the story) or an **optional scene** (it returns to the choice or continues the story after the choice). Any branch can require minimum trust levels for one or more story characters. Branches can be nested: a new branch can start from a message inside an existing branch. Name, color, type, ending and conditions can be changed later with the pencil in the header or the “…” menu in the left list.
6. **Branch buttons under the message.** A branching message shows exactly as many buttons as there are branches created from it. The active branch is filled with its own color; the others use a light tint. Clicking a button opens that branch; clicking the active button again collapses it, and clicking another button closes the previous branch and opens the new one. Clicking the branching message itself also collapses the open branches while leaving the buttons in place. Buttons wrap onto new rows when they do not fit.
7. **Several open branches at once.** Opening a branch at one anchor keeps branches that are already open at other anchors, provided the story tree can reach the new branch through their endings and parent line. Opening another option at the same anchor replaces only that option and closes its nested branches. A branch that ends the story or returns to a choice closes later branches that become unreachable.
8. **All branches in the left sidebar.** The vertical list updates immediately after a branch is created, renamed or deleted. Nesting is shown with indentation and guide lines, color with a dot and accent bar, and the message count on the right. Every nested branch is listed directly under its parent, even if it was created after other branches; siblings keep their creation order. Clicking a row only scrolls the feed to that branch’s location; it does not open or close branches or change the current branch.
9. **Import into Ren’Py.** A separate “Import into Ren’Py” button in the header opens a window with preview buttons for the story and relationship files, counters and a `label start` checkbox. The story and the optional relationship-variable file can be exported together or separately. Characters, dialogue, relationship effects, input-name prompts, conditional `menu` choices and jumps are generated by the dedicated module `renpad/rpy_export.py`.
10. **Interface language.** The **EN / RU** button in the header switches the entire interface between English and Russian without restarting the app: all panels, buttons, tooltips, dialogs, dates, messages, toasts and generated `.rpy` comments. The current branch, selected author and unsent draft are preserved, and the choice is stored in `settings.json`.
11. **Relationship panel.** When story characters exist, a panel on the right shows their trust along the route displayed in the editor: a colored avatar, the numeric value and a progress bar. Clicking a character expands branch-coloured source links that jump to the contributing messages. Effects outside the open route are shown under a separate caption with the same colored links.
12. **Light and dark theme.** The sun/moon button beside the **EN / RU** button switches the whole application between the light paper theme and the dark green theme. The current branch, selected message and unsent draft are preserved, and the choice is stored in `settings.json`.

Additional behavior:

- branch and character names are validated: empty names and case-insensitive duplicates are rejected;
- a character role is validated as a Python/Ren’Py identifier: Cyrillic, spaces, hyphens, a leading digit, keywords (`class`, `for`, …), reserved names (`menu`, `label`, `renpy`, `Character`, `narrator`, …) and names starting with `renpad_` are rejected with a clear message;
- messages cannot be empty; in the editor, `Ctrl+Enter` saves and `Esc` cancels;
- deleting a character does not delete their messages — the saved author snapshot remains in each message;
- editing a character updates their name, role (`define` name), color and glyph in all their messages;
- the root branch can be renamed and recolored but cannot be deleted;
- deleting a branch also deletes its nested branches and their messages, only after a confirmation that shows the counts;
- deleting a message closes the chain for the following message and removes branches attached to that message (with their subtrees), only after a confirmation showing the counts; if the open branch was removed, the parent branch opens;
- a branch is saved with its type and ending, so reopening a project preserves how it continues or returns to the story;
- the Ren’Py exporter adds a **“Continue”** menu option only when every branch at that message is an optional scene; story branches are the forward path themselves;
- if all characters are deleted, sending is disabled until a new character is created; the already typed text stays in the input field;
- only one character can be the main hero; a story character's maximum trust is from 1 to 99, and message effects are always positive additions capped at that maximum;
- relationship effects are stored on messages; deleting a story character removes its effects and branch conditions, and deleting the main hero removes name-input prompts;
- the first launch uses English; the language button switches to Russian and back, and the chosen language and theme are restored on the next start.

## Quick Start

Requirements: Python 3.10+ and PyQt5 5.15.x.

### Windows

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

If the environment is already configured, run `run.bat` or simply `python main.py`.

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

### Demo Story

```powershell
python main.py --demo
```

`--demo` creates a sample with three characters, six branches and nested forks in a `demo` subfolder and does not mix it with the main data. The sample persists between runs and can be edited freely.

### Command-Line Options

| Option | Purpose |
|---|---|
| `--data-dir DIR` | Store `data.json` in the given folder. Useful for a portable copy or a second profile. |
| `--demo` | Open the demo workspace in the `demo` subfolder. |
| `--version` | Print the version. |
| `-h`, `--help` | Show help. |

## Usage

### Language

The header has a compact language button that shows the active language code: **EN** or **RU**. Click it to switch to the other language.

- English is the default on first launch. The selected language is saved in `settings.json` next to `data.json` and restored on the next start.
- The switch is immediate and applies to the main window, sidebar, message cards, composer, dialogs, placeholders, error messages, dates, plural forms, toasts, the Ren’Py preview and the generated `.rpy` comments and “Continue” caption.
- The current branch, the selected author and any unsent draft in the message field are kept. The message feed returns to the latest message.
- Close the **Characters** window before switching: if it is open, RenPad shows a hint and keeps the current language so unsaved form changes are not lost.
- Starter characters and the `--demo` story are created in the language that is active when the data file is first created. Existing story content is never retranslated automatically — only the interface changes.

### Characters

1. Click “Characters” in the header or on the dark sidebar.
2. In the separate window, choose an existing character or click “New character”.
3. Enter a name. In “Role or caption · Ren’Py define name”, enter a Latin identifier such as `spark` or `guide_2`; it becomes the `define` name in `.rpy`:
   - only Latin letters, digits and `_` are allowed; the first character must be a letter or `_`;
   - the role must not match another character’s role, even in a different case;
   - Python keywords and Ren’Py reserved names (`menu`, `label`, `renpy`, `Character`, `narrator`, etc.) are not allowed.
   Choose a color and glyph. The preview at the bottom of the card shows the result immediately.
4. Choose the **character type**:
   - **Character** — narrator, background character or another ordinary speaking role.
   - **Main hero** — the player's character. The name in the editor is a placeholder such as «ГГ»; in the exported game the hero's display name becomes the name entered by the player at the marked message.
   - **Story character** — a character whose trust changes during the story. Set the **maximum trust** (1 to 99); message effects and branch conditions use this limit.
5. Click “Create character” / “Save changes”. The changes go into `data.json`, and the “FROM” list in the main window updates.

On first launch in English mode there are two starter characters: **Spark** (role `spark`) and **Beacon** (role `beacon`). The demo story also includes **Quiet Wind** with the role `wind`. In Russian mode the starter characters are «Искра» (`iskra`) and «Маяк» (`mayak`), and the demo includes «Тихий Ветер» (`wind`). Characters can be renamed, recolored or deleted in either language.

If an older `data.json` still has a Cyrillic role, the app opens the data but blocks export to `.rpy` and shows which character needs to be fixed.

![Character window](docs/screenshots/en/characters.png)

### Messages

1. Choose who is speaking in the “FROM” list.
2. Type the text and press `Enter` or click “Send”.
3. Each message offers:
   - **Copy** — the whole text to the clipboard; you can also select part of the text with the mouse and press `Ctrl+C`;
   - **Edit** — an inline editor; save with the button or `Ctrl+Enter`, cancel with the button or `Esc`;
   - **Branch** — create a new branch after this message;
   - **Delete** — delete the message after confirmation. The next message in the branch is reconnected to the previous message (or to the branch anchor). Branches created from this message, including their nested branches, are deleted with it; the confirmation shows the number of branches and messages.
4. Select a message to see a **plus button in a square** directly below it. The button opens the command list; currently it contains **“Ask for the player's name after this message”**. Choosing it adds a red oval **“Player name input”** command block after the message. The same menu item removes the command, and the × button on the command block does the same. Commands affect only their own message.
5. If a message gives relationship points, a small caption in its **top-right corner** shows them, for example **“Yuki +1”**. With several effects, the names are separated by dots (`Yuki +1 · Kit +2`). The caption uses each character's color and is also spoken by screen readers.

### Relationships

- Click a message card to select it. The selected card gets an accent border and, if the project has story characters, shows a round **heart** button. The heart opens a relationships-only dialog.
- In the dialog, choose a positive increase (0 means no change) for each story character. A message effect is applied after the line is shown and before any choice attached to that message; the trust value is capped at the character's maximum. Negative changes are not supported.
- The effect is also visible directly on the card: a small **“Name +N”** caption in the top-right corner, under the message time. This makes relationship changes readable without opening the heart dialog.
- The player-name prompt is a **separate message command**, not part of the heart dialog: add it through the plus button under the selected message. The exported `.rpy` uses `renpy.input` exactly there. The hero's name in RenPad remains a placeholder.
- The right panel shows all story characters and their trust **along the route currently displayed in the editor**. Besides the open branch and its visible ancestors, a route includes the parent's remaining messages after a joining branch, exactly as shown in the feed. Branches that are closed remain outside the open route, so their effects do not change the displayed value.
- Every row has the character's colored avatar, the numeric value such as `0 / 7` and a progress bar filled to the same share of the maximum. Click a character to expand the sources: each contribution is a branch-coloured link of the form `+N · branch · message`. Clicking a link opens the required branch and selects the message.
- Contributions outside the open route (other branches, or messages after the current selection) are listed under **“Outside the open path:”** as branch-coloured links too, so it is clear that the value can be higher elsewhere.

### Branches

- Click “Branch” under the desired message, enter a name, pick a color and choose the branch type and ending. The new branch opens immediately; its button appears under the message, and a “This branch is empty” hint is shown until the first message is sent.
- **Story branch** is part of the plot. It can **continue the common story** after the choice or **end the story**. A story branch is a route of its own: no automatic “Continue” is added when it is present.
- **Optional scene** is a side scene. It can **return to this choice** (the menu is shown again) or **continue the story after the choice**. The exporter adds a “Continue” option only when every branch at that message is an optional scene.
- **Availability conditions.** For each story character, enable a condition and choose a minimum trust level. All checked conditions must be met. In the exported menu the branch receives `"Branch name" if trust >= minimum`. When the requirements are not met, the branch stays visible in the menu as a greyed-out, disabled button that the player cannot select.
- The note at the bottom of the feed after the branch messages shows the branch type and what happens after it. For example, it names the parent branch where the story will continue or where the choice will be shown again.
- The feed shows the **whole chronology of the chosen route**, not only the currently open branch. After the exit note of a branch that joins its parent, the parent's remaining messages are shown below, then the parent's own exit note if it also joins, and so on up to the root. Earlier messages are never hidden. For example, on the route Main → Cafe → Tea the feed shows Main, then Cafe, then Tea, followed by the remaining Cafe messages and finally the remaining Main messages.
- Each continuous piece of a branch is enclosed in a rounded **frame in the branch color** with the branch name at the top. Messages of Cafe have a brown frame, messages of Tea have a yellow frame; when the route returns to Cafe after Tea, its remaining messages get their own Cafe-colored frame. Branch buttons and selected-message controls stay inside the frame of their message.
- Buttons under a message switch branches: only one continuation branch is open at each node. The active button is filled with the branch color and a chevron-up. Click it again to collapse that branch; click another branch button to close the current branch and open the new one.
- Other anchors may keep their own open branches. Opening a branch at a later anchor preserves earlier open branches when their endings return to the parent line and lead to the new anchor. A sibling at the same anchor replaces the open option there and closes its nested descendants; branches after an END or return-to-choice branch are closed because they are no longer reachable.
- Clicking a branch in the **left sidebar** jumps the feed to that branch's anchor message (or to the first root message for the main branch), not to the bottom of the story.
- To collapse open branches, click the active branch button or the branching message itself. Text selection still works: if a selection remains after clicking the message, collapsing does not happen.
- A nested branch is created in the same way: click “Branch” on a message inside an already open branch.
- Rename a branch or change its color, type or ending via the pencil next to the current branch title, or “…” in the left list → “Configure branch…”.
- Delete a branch via “…” → “Delete branch”, or “Configure branch…” → “Delete branch”. Nested branches and their messages are deleted with it after confirmation.

![Nested branch: the active button and a three-level tree on the left](docs/screenshots/en/branch-nested.png)

## Import into Ren’Py (.rpy)

Click **“Import into Ren’Py”** in the main window header. A dialog opens with two matching rounded preview buttons for the story and relationship files, counters for characters, branches and messages, two file checkboxes, and the checkbox “Add `label start` (for a new project)”.

![Ren’Py import dialog with a .rpy preview](docs/screenshots/en/rpy-export.png)

### What Goes into the File

- **Characters.** Every active character gets a line like:

  ```renpy
  define spark = Character("Spark", who_color="#CC6447")
  ```

  The `define` name comes from “Role or caption”, the display name from “Name”, and the color from the character’s color. The glyph and human-readable caption are not transferred to `.rpy`: the standard `Character` does not display them. If a character was deleted after sending messages, the exporter creates a separate `define` from the saved snapshot; if its role collides with a new character, a suffix is added (`spark_2`) so the lines never get mixed up.

  The **main hero** is different: the editor keeps a placeholder name (for example, «ГГ»), while the exported script uses a dynamic name:

  ```renpy
  default renpad_player_name = "ГГ"
  define hero = Character("[renpad_player_name]", who_color="#A63E56")
  ```

  If a message is marked with the player-name prompt, the generated script asks for the name at that point with `renpy.input`.
- **Messages.** Every message becomes a say statement:

  ```renpy
  spark "The sea roars on the left, the forest rises on the right."
  ```

  Quotes, backslashes, newlines, `[`, `{` and `%` are escaped so plain text cannot turn into Ren’Py interpolation or text tags. See the [Ren’Py text documentation](https://www.renpy.org/doc/html/text.html) for these characters.

  **Relationship effects** are emitted after the say statement and before a menu attached to the same message:

  ```renpy
  $ renpad_trust_yuki = min(7, renpad_trust_yuki + 2)
  ```

  The value is clamped at the story character's maximum, and only positive increases can be configured.
- **Branches.** A branching message produces a `menu` with one choice per branch. Each choice jumps to its own label:

  ```renpy
  label start:
      jump renpad_root

  label renpad_root:
      spark "The sea roars on the left, the forest rises on the right."
      menu:
          "Path to the Lighthouse":
              jump renpad_branch_1
          "Forest Trail":
              jump renpad_branch_2
          "River Path":
              jump renpad_branch_3
      return

  label renpad_branch_1:
      beacon "The salt wind stings our faces."
      return
  ```

  Unlike the editor, Ren’Py executes only the selected choice. The bodies of other branches are not inlined into `menu`; only jumps to their labels are generated. Service comments (`# Characters`, `# Branch: …`) and the “Continue” caption follow the active interface language: English mode writes `# Generated by RenPad.` and `"Continue"`, while Russian mode writes the Russian equivalents.

  **Availability conditions** become menu conditions:

  ```renpy
  menu:
      "Cafe" if renpad_trust_yuki >= 4 and renpad_trust_kit >= 2:
          jump renpad_branch_1
  ```

  When at least one branch has a nonzero requirement, the exported story starts with:

  ```renpy
  define config.menu_include_disabled = True
  ```

  This is the standard Ren’Py setting (available since 7.1.2) that keeps unsatisfied `if` choices visible as disabled buttons. A branch can be selected only when all of its requirements are satisfied. The setting applies to conditional menu choices in the generated story as a whole.

### Branch Types, Endings and “Continue”

The branch dialog controls where a branch leads after its own messages. The exporter turns every ending into an explicit Ren’Py jump:

- **Story branch → Continue the common story** — after the branch’s messages, `jump` goes to the continuation of the parent branch after the choice.
- **Story branch → End the story** — the branch ends with `return`.
- **Optional scene → Return to this choice** — `jump` returns to a dedicated menu label. The message that introduced the choice is not replayed.
- **Optional scene → Continue the story after the choice** — `jump` goes to the parent branch’s continuation after the choice.

The menu gets an automatic **“Continue”** choice (Russian UI: “Продолжить”) **when every branch at that message is an optional scene**. If all story branches at the message have availability conditions, a fallback Continue is added with the opposite condition, so the menu is never empty when none of the story branches is available. With disabled choices shown, that fallback Continue can also be visible but inactive while another story branch is available. For example, two optional scenes can produce:

```renpy
label renpad_root_choice_2:
    menu:
        "Park":
            jump renpad_branch_1
        "Cafe":
            jump renpad_branch_2
        "Continue":
            jump renpad_root_after_2

label renpad_branch_1:
    ...
    jump renpad_root_choice_2

label renpad_root_after_2:
    ...
```

Here both scenes return to the choice. If an optional scene is set to continue the story instead, its final instruction is `jump renpad_root_after_2`. Story branches are not offered with an extra Continue option; the player picks one of them, and each selected branch reaches the continuation or ending encoded by its own type and ending.

With gated story branches, the fallback looks like this:

```renpy
menu:
    "Cafe" if renpad_trust_yuki >= 4:
        jump renpad_branch_1
    "Continue" if not ((renpad_trust_yuki >= 4)):
        jump renpad_root_after_2
```

So the player cannot get stuck if the only story branches are locked.

If there are no messages after the choice, “Continue” ends the story, and an optional scene that continues the story also returns to the parent’s ending. Nested branches return to their direct parent’s continuation or exit, so at the top level this means the common main story. An empty branch receives `pass` followed by its ending instruction (`jump` or `return`) so its label remains valid.

### Labels and Entry Point

The generated file follows the same tree order as the sidebar. Labels are numbered and emitted depth-first: a branch is followed by its nested branches, then by the continuation of the parent branch; siblings keep their creation order. The final continuation label of the main branch is the last label in the file.

- Every label is prefixed with `renpad_`: the root is `renpad_root`, branches are `renpad_branch_1`, `renpad_branch_2`, … in branch-tree order (not by creation time when a nested branch belongs under an earlier parent). Tails after forks look like `renpad_root_after_2`. A choice that can be revisited gets its own label, for example `renpad_root_choice_2`; returning to it does not replay the introductory message. Branch names in any language never enter label names and cannot break the syntax.
- **“Add label start”** is checked by default. It suits a new project: save the file, put it into the `game/` folder of a Ren’Py project and run the project. Ren’Py compiles the `.rpy` automatically.
- If you add the file to an **existing** project, uncheck the option to avoid a second `label start`. Invoke the story from your own script:

  ```renpy
  jump renpad_root
  ```

  or `call renpad_root` if control should return to the caller after the story.

### Two Files: Story and Relationships

The export dialog has two independent file checkboxes:

- **Story** — `renpad_story.rpy` (or the name you choose). It contains character definitions, the hero's dynamic name, dialogue, branches, effects, conditions, the name input and `label start`.
- **Characters and relationships** — by default `renpad_relationships.rpy`. It contains the `default` trust variables and maximum constants for story characters. This checkbox is disabled when the project has no story characters.

With both boxes checked, two save dialogs open one after another: first for the story file, then for the relationships file. The second dialog starts with the derived path in the same folder, but you can rename the file or choose another folder. If the second dialog is cancelled, nothing is written. The relationships file must not have the same path as the story file.

The story file expects the relationship variables from the second file, so keep both files in the project's `game/` folder. If the story actually uses relationship effects or conditions and is exported without the relationship file, the dialog shows a warning. Story-only export has no dependency when the project has no story characters or the story does not reference trust variables.

Only the relationship file can be exported to update trust defaults and maximums without rewriting the story. Both files are written atomically. The default relationships path is derived from the story path: `renpad_story.rpy` suggests `renpad_relationships.rpy`, while another base name suggests `<name>_relationships.rpy`.

Before re-importing changed scripts into an existing Ren’Py project, delete the old RenPad-generated story and relationships `.rpy` files from that project, then import the new versions. Leaving the old imports beside the new ones can cause duplicate labels, variables and character definitions. This warning applies only to RenPad’s imported script files, not to the other files of the project.

### What Is Not Exported

The export is intentionally limited to the generated dialogue, branches, characters, trust variables and conditions. The `.rpy` contains no:

- backgrounds, sprites, images or avatars;
- music, sound effects or voice;
- custom screens, fonts, choice-button colors or app styling;
- arbitrary variables, custom conditions, transitions, animations or arbitrary Python code outside the generated relationship and branch system.

Branch colors and character glyphs are features of the RenPad interface and are not carried into a standard Ren’Py script. The generated files use Ren’Py’s default look and contain `define`, `default`, `label`, say statements, `menu` with conditions, `jump`, `return`, `pass`, the `define config.menu_include_disabled = True` setting for relationship-gated choices, and generated Python assignments for relationship effects and name input. No custom Ren’Py screens are generated; if you want an on-screen relationship display, add it to the Ren’Py project separately.

### Errors and Saving

- If an active character has an invalid role (for example, a leftover from an older app version), the “Save .rpy…” button is disabled, the dialog lists the problem, and “Fix characters” opens the character window.
- Each selected file is written atomically as UTF-8: a temporary `.tmp`, `fsync`, then replacement of the target. If writing fails, the dialog shows the error instead of pretending the files were saved.
- After a successful save you can click “Save again”, or change the checkboxes and build another variant.
- The `.rpy` extension is added automatically if you omit it in the save dialog.

## Data Storage

| System | Main file |
|---|---|
| Windows | `%APPDATA%\RenPad\data.json` |
| macOS | `~/Library/Application Support/RenPad/data.json` |
| Linux | `$XDG_DATA_HOME/renpad/data.json` or `~/.local/share/renpad/data.json` |

The path can be overridden with `--data-dir` or the `RENPAD_DATA_DIR` environment variable. The exact path of the currently open file is shown in the tooltip of “Autosave on”.

The interface language and theme are stored in `settings.json` in the same folder, for example `{"language": "en", "theme": "dark"}`. English and the light theme are used when the file is missing or contains unsupported values. The file is written atomically and preserves any additional keys.

The file format is version `3` and has three main lists. Characters record their type and, for story characters, maximum trust; branches record type, ending and entry conditions; messages record effects and the player-name prompt:

```json
{
  "version": 3,
  "characters": [
    {
      "id": "ch_…",
      "name": "Beacon",
      "role": "beacon",
      "color": "#3F7C85",
      "glyph": "moon",
      "kind": "character",
      "max_trust": 0
    },
    {
      "id": "ch_yuki",
      "name": "Yuki",
      "role": "yuki",
      "color": "#B95474",
      "glyph": "leaf",
      "kind": "story",
      "max_trust": 7
    }
  ],
  "branches": [
    {
      "id": "root",
      "name": "Main branch",
      "color": "#2F5D50",
      "parent_branch_id": null,
      "anchor_message_id": null,
      "kind": "story",
      "ending": "end",
      "conditions": []
    },
    {
      "id": "br_…",
      "name": "Path to the Lighthouse",
      "color": "#3F7C85",
      "parent_branch_id": "root",
      "anchor_message_id": "msg_…",
      "kind": "optional",
      "ending": "join",
      "conditions": [
        {"character_id": "ch_yuki", "min_trust": 4}
      ]
    }
  ],
  "messages": [
    {
      "id": "msg_…",
      "branch_id": "br_…",
      "parent_id": "msg_…",
      "author_id": "ch_…",
      "author": {
        "id": "ch_…",
        "name": "Beacon",
        "role": "beacon",
        "color": "#3F7C85",
        "glyph": "moon"
      },
      "text": "The salt wind stings our faces…",
      "created_at": "2026-12-30T15:31:02+00:00",
      "edited_at": null,
      "effects": [
        {"character_id": "ch_yuki", "amount": 2}
      ],
      "prompt_player_name": false
    }
  ]
}
```

Tree structure:

- `branches` is the branch tree; the root branch has `id = "root"`, others have `parent_branch_id` and `anchor_message_id`, the message after which the branch starts;
- `kind` is `story` or `optional`; `ending` is `end` (story branch only), `choice` (optional scene only) or `join` (either type). `join` continues the parent branch after the choice; `choice` returns to the choice menu; `end` ends the story;
- for characters, `kind` is `character`, `protagonist` or `story`; only a `story` character has `max_trust` greater than 0 (from 1 to 99). There can be at most one `protagonist`;
- `conditions` on a branch is a list of `{"character_id", "min_trust"}` requirements for story characters; all requirements must be met;
- `effects` on a message is a list of positive `{"character_id", "amount"}` increases for story characters; `prompt_player_name` is true on the message after which the player enters the main hero's name;
- messages inside one branch form a linear chain via `parent_id`; the first message of a branch points to its `anchor_message_id`;
- `author` in a message is a snapshot of the author card; it stays even if the character is deleted;
- `role` is the Latin identifier used for `define` in Ren’Py; active characters have unique roles (case-insensitive). Legacy data with a Cyrillic role still loads, but must be fixed before export to `.rpy`;
- `edited_at` is filled in when the message is edited;
- story text, names and branch names are user content and are not translated when the interface language changes.

Files written by earlier versions are upgraded automatically on first load: characters default to `character` with no trust, branches to `story` + `end`, messages to no effects and no name prompt. Files saved by the current version use format version 3 and cannot be opened by released RenPad 1.0.x or 1.1.x. An intermediate draft format 4 with a branch-visibility flag is also accepted: the flag is ignored and the file is saved as format 3.

Saving is atomic: the data is written and `fsync`-ed to a temporary `data.json.tmp`, then `os.replace` moves it over `data.json`. A sent message therefore never leaves a half-written file. If `data.json` is corrupted or has an unknown version, the app backs it up as `data.corrupt-YYYYMMDD-HHMMSS.json`, starts a new workspace and shows a notice. A single running instance always keeps the file consistent. Two copies running concurrently against the same data folder are not synchronized — use a separate `--data-dir` for a second profile.

## Vector Graphics

- `renpad/icons.py` — 35 SVG icons: branch, send, copy, edit, characters, `.rpy` file, language globe, sun/moon for the theme, heart, trash, palette, character glyphs, warnings and more. Each icon is a set of SVG paths rendered in the required color and size, including High DPI.
- `renpad/widgets.py` — vector avatars (colored circle + glyph), logo, color dots, branch connector and message cards (drawn in `paintEvent`).
- `renpad/chat.py` — feed background with a dot grid and soft color spots, empty-state illustration, empty-branch hint and the note showing where the current branch leads.
- `renpad/dialogs.py` — vector color swatches with a checkmark, glyph buttons, confirmation badges.
- `renpad/rpy_dialog.py` — vector checkbox, import button icon and a dark `.rpy` preview; there are no bitmap elements here either.
- `app_icon()` in `icons.py` draws the application icon in six sizes via `QPainter`.

Branch heading colors are computed by `readable_on()`: if the branch color has insufficient contrast against the background, it is shifted toward dark ink (on light backgrounds) or light paper (on dark backgrounds) until the contrast is readable. A light custom color therefore never “disappears” in a heading.

## Project Structure

| Path | Purpose |
|---|---|
| `main.py`, `run.bat` | Application entry points. |
| `requirements.txt` | The only dependency — `PyQt5>=5.15,<6`. |
| `LICENSE` | MIT license text for the project’s original materials. |
| `README.md`, `README_RU.md` | English and Russian documentation. |
| `renpad/app.py` | CLI, data-folder selection, `QApplication` creation, main-window startup. |
| `renpad/storage.py` | `Character`, `Branch`, `Message`, the `Store`, character types, trust effects, branch conditions, schema migration, validation, atomic saving and recovery. |
| `renpad/theme.py` | Palette, fonts, QSS, contrast calculations for headings and disabled controls. |
| `renpad/icons.py` | SVG icons and the application icon. |
| `renpad/i18n.py` | English source strings, the Russian translation catalog, plurals, language setting load/save, missing-translation diagnostics. Pure Python, shared by the UI, storage and exporter. |
| `renpad/widgets.py` | Vector primitives, `ElidedLabel`, `FlowLayout`, message card with relationship-effect caption, selection and heart action, numeric field with explicit vector step buttons, branch buttons, character picker, toast. |
| `renpad/sidebar.py` | Dark sidebar with all branches and the current-branch header. |
| `renpad/chat.py` | Scrollable feed of branch-coloured route frames, message selection, command plus/card, branch buttons, empty states and branch-exit notes. |
| `renpad/composer.py` | Input panel: author, text, send button, branch context. |
| `renpad/dialogs.py` | Character window, branch creation/editing dialog with conditions, relationships-only message effects dialog, confirmations. |
| `renpad/main_window.py` | Main window and wiring between components. |
| `renpad/rpy_export.py` | Standalone `.rpy` generator: `define`, `default`, disabled relationship-gated menu choices, escaping, labels, `menu`, story/optional endings, conditions, relationship effects, name input, return-to-choice, the optional relationship-variables file, synthetic authors, atomic writing. Has no Qt dependency. |
| `renpad/rpy_dialog.py` | “Import into Ren’Py” window: rounded story/relationship preview buttons, file checkboxes, checks, `start` checkbox, separate save dialogs for both files and saving. |
| `renpad/relationships.py` | Pure-Python relationship snapshots along the route displayed in the editor, including contributions outside the open route. |
| `renpad/relationship_panel.py` | Right-hand relationship panel with avatars, numeric values, progress bars and branch-coloured links to source messages. |
| `renpad/demo.py` | Demo story for `--demo` in English and Russian. |
| `renpad/utils.py` | Localized date formatting and text shortening. |
| `tests/test_storage.py` | 35 tests for the model, saving, character types and trust, effects and name prompts, branch types, endings and conditions, chronological join routes, preservation and pruning of several open branches, schema migration, branch-tree ordering, message deletion and relinking, Latin roles and file recovery. |
| `tests/test_rpy_export.py` | 30 tests for the `.rpy` generator: characters, protagonist name input, relationship effects, conditional menus and disabled gated choices, fallback Continue, story and optional endings, return-to-choice, hierarchy order and label numbering, relationship variables, deleted authors, validation, atomic writing. |
| `tests/test_i18n.py` | 9 tests for the language core: English source strings, Russian catalog coverage and placeholders, plurals, settings round-trip, language-specific seeds/demo, English `.rpy`, localized dates. |
| `tests/test_ui.py` | 52 interface tests: sending, copying, editing, deleting messages, character types, step-button fields, effects and their card captions, the name-prompt command and its plus menu, relationship panel with progress and source links, non-closing sidebar navigation, keeping branches with compatible anchors open, active branch button collapse, branch frames and continuation tails, branch types, endings, conditions, rounded export preview buttons, second save dialog for relationships, cancellation and path validation, light/dark theme persistence, English UI and switching EN ↔ RU. |
| `tests/test_relationships.py` | 4 tests for relationship values along the displayed route, several open branches, maximum clamping, selected-message limits and hidden sources. |
| `RenPad.spec`, `requirements-build.txt` | PyInstaller specification and build-only dependency pins. |
| `assets/renpad.ico`, `assets/version_info.txt` | Windows application icon and version resource used by the build. |
| `tools/build_release.ps1`, `tools/make_release_zip.py` | Portable release build/staging and standards-compliant ZIP creation. |
| `release/RenPad/` | Release documentation, license texts and local staging for `RenPad.exe` and `_internal\` (compiled files and archives are ignored by Git). |
| `tools/make_screenshots.py` | Rebuilds both the English and Russian README screenshots. |
| `docs/screenshots/en/`, `docs/screenshots/ru/` | Screenshots produced from the demo data in the corresponding interface language. |

## Tests

```powershell
python -m unittest discover -s tests -v
```

The tests do not require pytest. UI tests enable Qt’s offscreen mode themselves, so they can run without a visible window; on Windows they also point Qt at the system font folder. Each test uses a separate temporary folder inside `.test-tmp` that is removed after completion.

What is covered:

- saving and reloading message text, author, color, glyph, timestamp, branch and parent;
- rejecting empty messages, empty names and duplicates;
- three or more branches after one message, nested branches, switching the visible chain;
- branch types and endings, valid/invalid combinations, saving/reloading them and automatic migration of version 1 files;
- nested branches stay directly under their parent in the sidebar even when they were created after sibling branches;
- deleting a message reconnects the chain, cascades branches attached to it and switches away from an open branch that was removed;
- character types, the single-main-hero rule, maximum trust, the version 2 → 3 migration and the interim format 4 draft loading as the current format;
- positive message effects, the player-name prompt, branch-condition validation and cleanup when a character is deleted;
- relationship-gated menu choices stay visible as disabled buttons via `define config.menu_include_disabled = True`; the setting is omitted when no real trust requirement exists;
- the chronological route with join tails, continuation frames in branch colors, and the rule that a story ending stops the route;
- several open branches at different anchors, replacement of a conflicting sibling, removal of unreachable branches and their descendants, and multi-branch relationship sources;
- the relationship-effect caption on message cards;
- relationship values along the displayed route, clamping at the maximum, selected-message limits and hidden sources;
- deleting a branch with its subtree and protecting the root branch;
- updating author snapshots when a character is edited and preserving snapshots after deletion;
- validating the role as a Latin identifier: Cyrillic, spaces, hyphens, a leading digit, keywords and Ren’Py reserved names are rejected; case-insensitive role duplicates are forbidden;
- recovering from corrupted JSON with a backup copy;
- sending via the button and `Enter`, `Shift+Enter`, choosing the author;
- copying to the clipboard, editing, cancelling and rejecting empty text in the editor;
- switching branches with buttons, collapsing an active branch both by its button and by clicking a message, sidebar navigation that only scrolls and keeps open branches intact, updating the list after branch creation;
- no blank tail below the feed and recalculating composer width when the window narrows;
- creating, editing and deleting characters and branches in their windows, including validation errors;
- generating `define` from role, name and color; escaping quotes, slashes, brackets, braces and percent signs;
- story branches → alternatives without an automatic “Continue”; optional scenes → “Continue” only when all branches at the choice are optional;
- story branches joining the common continuation, optional scenes returning to the choice or continuing after it, nested joins, empty branches and the end-of-story return;
- label numbering and label order follow the branch tree; the final continuation of the main branch is generated last;
- preserving authors deleted after sending messages and disambiguating colliding roles with a suffix;
- blocking export for legacy Cyrillic or duplicate roles, the “Fix characters” button, preview and the `label start` checkbox;
- saving `.rpy` from the import window and from the header button, adding the extension and leaving no temporary files, choosing a separate folder/name for the relationships file, cancelling the second dialog and rejecting the same path for both files;
- English source strings and a complete Russian catalog (all `tr()` keys, matching placeholders), plural forms in both languages and localized dates;
- saving/loading the language and theme in `settings.json`, including atomic write, preserving extra keys, fallback for unknown/corrupt files;
- English and Russian starter characters and demo stories (3 characters, 6 branches, 13 messages); English `.rpy` output contains English comments and labels and no Cyrillic, while an optional-scene fork gets the English “Continue”;
- switching the interface with the header button while preserving the current branch, selected author and unsent draft;
- blocking the language switch while the Characters window is open, then reopening that window in the new language;
- switching the light/dark theme from the header button, preserving the draft and saving the choice; blocking the switch while the Characters window is open;
- English UI labels/actions and English `.rpy` preview, plus `--version` smoke checks.
- the relationships-only heart dialog, message command plus/menu/card, numeric step buttons, relationship panel with avatars, progress bars and colored source links, branch condition dialog and separate story/relationship export files.
- the effect caption, the active branch button toggle, the non-closing sidebar scroll to a branch, the light/dark theme and the separate relationship-file save dialog.

### Verified

- Python 3.12.8, PyQt5 5.15.11, Windows;
- 130 tests: 35 storage, 30 `.rpy` generator, 9 i18n, 52 UI, 4 relationship-state tests — all passing;
- the app launches normally (`python main.py`), in demo mode and with an overridden data folder;
- the portable Windows build for 1.2.1 was assembled with PyInstaller 6.16.0: `RenPad.exe` starts from `release/RenPad`, creates schema 3 data in an isolated folder, and the ZIP contains the executable, `_internal`, documentation and licenses;
- generated `.rpy` files are covered by text-level tests; an earlier export with story-branch joins and optional-scene returns was imported into a real Ren’Py project and played through successfully;
- the import of both exported files (story and relationships) into a Ren’Py project was checked manually and works; the protagonist name input, relationship variables, message effects and conditional menus are also covered by automated tests and preview checks;
- the Ren’Py CLI/SDK is not installed in the automated test environment, so `renpy lint` is not part of the automated run; generated files are checked against the Ren’Py documentation.

## Licenses

### Project License — MIT

All original project materials — source code, documentation, tests, vector graphics and screenshots — are released under the **MIT License**. The full text is in [LICENSE](LICENSE).

`Copyright (c) 2026 Ve1var`

### Third-Party Components

The project uses the components below but does not vendor their source code. They remain under their own licenses:

| Component | How it is used | License |
|---|---|---|
| **PyQt5 5.15.x** | GUI toolkit, the only dependency in `requirements.txt` | **GNU GPL v3** or a commercial license from Riverbank Computing |
| **PyQt5-Qt5 (Qt 5.15)** | Qt libraries shipped in the PyQt5 wheel | **GNU LGPL v3** (Qt is also available under other terms from its rights holder) |
| **PyQt5-sip** | Python/C++ binding layer installed with PyQt5 | **BSD 2-Clause** |
| **Python 3** | Runtime | **Python Software Foundation License Version 2** |
| **System fonts** (Segoe UI, Georgia, Cascadia Mono, Consolas) | Requested by name at runtime; font files are not part of the project | Licenses of the respective operating systems and rights holders |

### What GNU GPL v3 Means for Redistribution

PyQt5 is available under **GNU GPL v3** or a commercial license from Riverbank Computing. If you distribute a build that uses PyQt5 under GPL v3, the **combined work** — the RenPad source, PyQt5 and the Qt libraries — must be distributed in compliance with GNU GPL v3: provide the corresponding source code, license texts and notices, and satisfy the remaining conditions of that license. A commercial PyQt license removes that obligation specifically for PyQt5.

The original source files of RenPad are licensed under MIT, which is compatible with GNU GPL v3. GPL v3 obligations apply to the use of PyQt5 in a distributed build; they do not relicense the original RenPad source under GPL. The PyQt5-Qt5 libraries are distributed under GNU LGPL v3, which also imposes its own distribution requirements (notices, the ability to replace the libraries, and so on).

**Ren’Py is not bundled** with this project and is distributed separately under its own licenses. Generated `.rpy` files contain your story text and standard Ren’Py statements; they do not include Ren’Py engine source code. Stories, images, audio and other materials you add to a Ren’Py project remain under the licenses you choose for them.

> This section is an informational overview, not legal advice. Before distributing a build, review the full license texts and consult a qualified lawyer if necessary.

## Screenshots

The screenshots are built from the demo story in both languages by:

```powershell
python tools/make_screenshots.py
```

The script uses the temporary `.screenshots-tmp` folder and does not touch your data. It writes `main.png`, `branch-nested.png`, `rpy-export.png` and `characters.png` into `docs/screenshots/en/` and `docs/screenshots/ru/`. The English README shows the English set; the Russian README ([README_RU.md](README_RU.md)) shows the Russian set.

# Credits

Built with the assistance of AI coding tools (DeepSeek Harness).
