"""Internationalization for RenPad (English source, Russian catalog).

The module is pure Python and does not depend on Qt, so the storage layer and
the Ren'Py exporter can use the same translation function as the interface.
The active language is stored in ``settings.json`` next to ``data.json``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = ("en", "ru")
LANGUAGE_NAMES = {"en": "English", "ru": "Русский"}
SETTINGS_FILENAME = "settings.json"

_current_language = DEFAULT_LANGUAGE
_missing_translations: set[str] = set()


def normalize_language(language: str | None) -> str:
    return language if language in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def get_language() -> str:
    return _current_language


def set_language(language: str | None) -> str:
    global _current_language
    _current_language = normalize_language(language)
    return _current_language


def language_name(language: str | None = None) -> str:
    return LANGUAGE_NAMES[normalize_language(language or _current_language)]


def _read_settings(data_dir: str | os.PathLike[str]) -> dict:
    path = Path(data_dir) / SETTINGS_FILENAME
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def load_language(data_dir: str | os.PathLike[str]) -> str:
    return normalize_language(load_setting(data_dir, "language"))


def save_language(data_dir: str | os.PathLike[str], language: str) -> None:
    save_setting(data_dir, "language", normalize_language(language))


def load_setting(data_dir: str | os.PathLike[str], key: str, default=None):
    """Read one extra key from settings.json, keeping language handling separate."""
    return _read_settings(data_dir).get(key, default)


def save_setting(data_dir: str | os.PathLike[str], key: str, value) -> None:
    """Atomically update one key in settings.json while preserving all others."""
    directory = Path(data_dir)
    directory.mkdir(parents=True, exist_ok=True)
    settings = _read_settings(directory)
    settings[key] = value
    path = directory / SETTINGS_FILENAME
    temp = path.with_name(path.name + ".tmp")
    try:
        with temp.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(settings, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    except Exception:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def tr(text: str, **kwargs) -> str:
    """Return ``text`` in the active language and format named placeholders."""
    template = text
    if _current_language == "ru":
        translated = RU_TRANSLATIONS.get(text)
        if translated is None:
            _missing_translations.add(text)
        else:
            template = translated
    return template.format(**kwargs) if kwargs else template


_EN_PLURALS = {
    "message": ("message", "messages"),
    "branch": ("branch", "branches"),
    "character": ("character", "characters"),
    "problem": ("problem", "problems"),
}
_RU_PLURALS = {
    "message": ("сообщение", "сообщения", "сообщений"),
    "branch": ("ветка", "ветки", "веток"),
    "character": ("персонаж", "персонажа", "персонажей"),
    "problem": ("проблема", "проблемы", "проблем"),
}


def plural_text(number: int, unit: str, language: str | None = None) -> str:
    """Return a counted noun phrase, e.g. ``3 branches`` / ``3 ветки``."""
    lang = normalize_language(language) if language is not None else _current_language
    if lang == "ru":
        one, few, many = _RU_PLURALS[unit]
        mod_100 = abs(number) % 100
        mod_10 = abs(number) % 10
        if 11 <= mod_100 <= 19:
            form = many
        elif mod_10 == 1:
            form = one
        elif 2 <= mod_10 <= 4:
            form = few
        else:
            form = many
        return f"{number} {form}"
    one, many = _EN_PLURALS[unit]
    return f"{number} {one if abs(number) == 1 else many}"


def missing_translations() -> list[str]:
    """Keys requested in Russian mode that have no Russian translation yet."""
    return sorted(_missing_translations)


def reset_missing_translations() -> None:
    _missing_translations.clear()


# English source strings are keys; values are Russian translations.
RU_TRANSLATIONS: dict[str, str] = {
    # Application and recovery
    "Could not open the data folder:\n{folder}\n\n{error}\n\nTry launching the app with --data-dir pointing to an accessible folder.": "Не удалось открыть папку с данными:\n{folder}\n\n{error}\n\nПопробуйте запустить приложение с параметром --data-dir, указав доступную папку.",
    "Data file recovered": "Файл данных восстановлен",
    "The previous data.json could not be read, so the app started a new workspace. A damaged copy was saved next to it:\n{backup}": "Прежний файл data.json не удалось прочитать, поэтому приложение начало новое пространство. Повреждённая копия сохранена рядом:\n{backup}",
    "Got it": "Понятно",
    "RenPad — branching dialogues": "RenPad — ветвящиеся диалоги",
    # Empty state and chat
    "Your story starts here": "Здесь начинается ваша история",
    "Write the first message, create characters, and keep the conversation going in new branches — each with its own name and color.": "Напишите первое сообщение, создайте персонажей и продолжайте разговор в новых ветках — у каждой будет своё название и цвет.",
    "Create character": "Создать персонажа",
    "Write a message": "Написать сообщение",
    "The “{name}” branch is empty for now": "Ветка «{name}» пока пуста",
    "Write the first message in the field below — it will start this branch.": "Напишите первое сообщение в поле ниже — оно начнёт эту ветку.",
    "Choose a voice": "Выберите голос",
    "Create a character or pick a ready one.": "Создайте персонажа или возьмите готового.",
    "It is saved as soon as you send it.": "Оно сохранится сразу после отправки.",
    "Branch the story": "Разветвите историю",
    "Click “Branch” under any message.": "Нажмите «Ветка» под любым сообщением.",
    # Composer
    "FROM": "ОТ ИМЕНИ",
    "Choose which character sends the message": "Выберите, от имени какого персонажа отправить сообщение",
    "Main branch": "Основная ветка",
    "Write a message…": "Напишите сообщение…",
    "Enter — send  ·  Shift+Enter — new line": "Enter — отправить  ·  Shift+Enter — новая строка",
    "Send": "Отправить",
    "Send the message and save it immediately (Enter)": "Отправить сообщение и сразу сохранить его (Enter)",
    "Branch “{name}”": "Ветка «{name}»",
    "The new message will be added to the “{name}” branch": "Новое сообщение будет добавлено в ветку «{name}»",
    "Create a character first — you will write on their behalf": "Сначала создайте персонажа — от его имени вы будете писать",
    # Common actions
    "Continue": "Продолжить",
    "Cancel": "Отмена",
    "Delete": "Удалить",
    "Close": "Закрыть",
    "Save": "Сохранить",
    "Save changes": "Сохранить изменения",
    "Create branch": "Создать ветку",
    "Delete branch": "Удалить ветку",
    "Delete branch?": "Удалить ветку?",
    "Another color…": "Другой цвет…",
    "Choose a custom color…": "Выбрать свой цвет…",
    "Custom color": "Свой цвет",
    # Message card
    "Click the message to hide its branches": "Нажмите на сообщение, чтобы скрыть ветки",
    "Copy": "Копировать",
    "Edit": "Изменить",
    "Branch": "Ветка",
    "Ctrl+Enter — save · Esc — cancel": "Ctrl+Enter — сохранить · Esc — отмена",
    "Copied": "Скопировано",
    "Message text copied": "Текст сообщения скопирован",
    "Message text copied to the clipboard": "Текст сообщения скопирован в буфер обмена",
    "Message text cannot be empty.": "Текст сообщения не может быть пустым.",
    "Delete message": "Удалить сообщение",
    "Delete message?": "Удалить сообщение?",
    "Message deleted": "Сообщение удалено",
    "Could not delete the message: data could not be written to disk.": "Не удалось удалить сообщение: данные не записались на диск.",
    "The message “{message}” will be deleted. This action cannot be undone.": "Сообщение «{message}» будет удалено. Это действие нельзя отменить.",
    "The message “{message}” and the branches attached to it will be deleted: {branches}, {messages} in total. This action cannot be undone.": "Сообщение «{message}» и привязанные к нему ветки будут удалены: {branches}, {messages} всего. Это действие нельзя отменить.",
    "CONTINUE IN A BRANCH": "ПРОДОЛЖИТЬ В ВЕТКЕ",
    "Unnamed": "Без имени",
    "Participant": "Участник",
    "No characters": "Нет персонажей",
    "The “{name}” branch is open. Click the button to hide it.": "Ветка «{name}» открыта. Нажмите на кнопку, чтобы свернуть её.",
    "Open the “{name}” branch": "Открыть ветку «{name}»",
    "Branch {name}": "Ветка {name}",
    ", open": ", открыта",
    # Sidebar and header
    " · root branch": " · основная ветка",
    " · depth {depth}": " · вложенность {depth}",
    "{messages} in this branch": "{messages} в ветке",
    "Configure branch: name, color or deletion": "Настроить ветку: название, цвет или удаление",
    "Actions for branch {name}": "Действия с веткой {name}",
    ", current": ", текущая",
    "stories that continue": "разговоры с продолжением",
    "ALL BRANCHES": "ВСЕ ВЕТКИ",
    "How many branches are in the tree": "Сколько веток в дереве",
    "A new branch starts from a message": "Новая ветка создаётся из сообщения",
    "Click “Branch” under the desired message, set a name and a color — the branch button will appear right under that message.": "Нажмите «Ветка» под нужным сообщением, задайте название и цвет — кнопка ветки появится прямо под этим сообщением.",
    "Characters": "Персонажи",
    "Autosave is on": "Автосохранение включено",
    "Every change is written to data.json immediately. Sent messages keep their text, author and color.": "Каждое изменение сразу записывается в data.json. Отправленные сообщения сохраняют текст, автора и цвет.",
    "Open characters, {characters}": "Открыть персонажей, {characters}",
    "Autosave is on. Data file:\n{path}": "Автосохранение включено. Файл данных:\n{path}",
    "CURRENT BRANCH": "ТЕКУЩАЯ ВЕТКА",
    "No messages yet": "Пока нет сообщений",
    "Language: {language}. Click to switch to {other}.": "Язык: {language}. Нажмите, чтобы переключить на {other}.",
    "Change language. Current language: {language}": "Сменить язык. Текущий язык: {language}",
    "Open the character creation and editing window": "Открыть окно создания и редактирования персонажей",
    "Generate a .rpy for Ren’Py: characters, text and working branches": "Сформировать .rpy для Ren’Py: персонажи, текст и рабочие ветки",
    "Import the story into Ren’Py": "Импорт истории в Ren’Py",
    "Import into Ren’Py": "Импорт в Ren’Py",
    "{messages}  ·  {branches} in the tree": "{messages}  ·  {branches} в дереве",
    "Configure branch: name and color": "Настроить ветку: название и цвет",
    "Configure current branch": "Настроить текущую ветку",
    # Characters window
    "Glyph “{label}”": "Значок «{label}»",
    "Glyph {label}": "Значок {label}",
    ", selected": ", выбран",
    "Characters — RenPad": "Персонажи — RenPad",
    "CHARACTERS": "ПЕРСОНАЖИ",
    "Who is speaking?": "Кто говорит?",
    "Create voices for your story — each one gets a name, a Ren’Py role and a color.": "Создавайте голоса вашей истории — у каждого будет имя, роль для Ren’Py и цвет.",
    "New character": "Новый персонаж",
    "Messages keep the name and color of the author even if the card is edited or deleted.": "Сообщения сохраняют имя и цвет автора, даже если карточку изменить или удалить.",
    "CHARACTER CARD": "КАРТОЧКА ПЕРСОНАЖА",
    "The name, Ren’Py role, color and glyph appear on the card and in messages.": "Имя, роль для Ren’Py, цвет и значок появятся в карточке и сообщениях.",
    "NAME": "ИМЯ",
    "For example, Asya": "Например, Ася",
    "Character name": "Имя персонажа",
    "ROLE OR CAPTION · BASE OF REN’PY DEFINE": "РОЛЬ ИЛИ ПОДПИСЬ · ОСНОВА ИМЕНИ REN’PY",
    "iskra, guide, wind…": "iskra, guide, wind…",
    "Role or caption — base of the generated Ren’Py define": "Роль или подпись — основа генерируемого имени define в Ren’Py",
    "Latin letters, digits and “_” only; starts with a letter or “_”. For example: iskra. The generated define is renpad_char_iskra. The role must be unique among all characters.": "Только латинские буквы, цифры и «_»; имя начинается с буквы или «_». Например: iskra. Сгенерированное имя define будет renpad_char_iskra. Роль должна быть уникальной среди всех персонажей.",
    "COLOR": "ЦВЕТ",
    "GLYPH": "ЗНАЧОК",
    "HOW THE CHARACTER WILL APPEAR IN THE CONVERSATION": "ТАК ПЕРСОНАЖ ПОЯВИТСЯ В ПЕРЕПИСКЕ",
    "Ren’Py role": "Роль для Ren’Py",
    "“Hi! I’m starting this story.”": "«Привет! Я начинаю эту историю».",
    "Nobody here yet.\nCreate your first character and they will appear here.": "Пока никого.\nПридумайте первого персонажа — он появится здесь.",
    "Character card": "Карточка персонажа",
    "Choose a character color": "Выберите цвет персонажа",
    "Unsaved changes": "Несохранённые изменения",
    "Character card changes are not saved. Close the window without saving?": "Изменения в карточке персонажа не сохранены. Закрыть окно без сохранения?",
    "Character card changes are not saved. Continue without them?": "Изменения в карточке персонажа не сохранены. Продолжить без них?",
    "Stay": "Остаться",
    "Saved": "Сохранено",
    "Delete character?": "Удалить персонажа?",
    "“{name}” will disappear from the list. Messages will remain in the conversation with the saved name and color of the author.": "«{name}» исчезнет из списка. Сообщения останутся в переписке с сохранённым именем и цветом автора.",
    "“{name}” will disappear from the list. Messages will remain in the conversation with the saved name and color of the author.{warning}": "«{name}» исчезнет из списка. Сообщения останутся в переписке с сохранённым именем и цветом автора.{warning}",
    "Character deleted": "Персонаж удалён",
    "Could not save data to disk. Check access to the data folder.": "Не удалось сохранить данные на диск. Проверьте доступ к папке с данными.",
    "Could not save changes to disk.": "Не удалось сохранить изменения на диск.",
    # Branch dialog
    "No message selected for branching.": "Не выбрано сообщение для ответвления.",
    "New branch — RenPad": "Новая ветка — RenPad",
    "Branch settings — RenPad": "Настройка ветки — RenPad",
    "NEW BRANCH": "НОВАЯ ВЕТКА",
    "BRANCH SETTINGS": "НАСТРОЙКИ ВЕТКИ",
    "Where will this branch lead?": "Куда поведёт эта ветка?",
    "The branch will appear under the selected message. You can change its name and color at any time.": "Ответвление появится под выбранным сообщением. Название и цвет можно изменить в любой момент.",
    "Configure the branch": "Настройте ветку",
    "Rename the branch or choose another color. It applies to the button under the source message.": "Переименуйте ветку или выберите другой цвет. Он применяется к кнопке под исходным сообщением.",
    "Branching from a message · {author}": "Ответвляем от сообщения · {author}",
    "BRANCH NAME": "НАЗВАНИЕ ВЕТКИ",
    "Branch name": "Название ветки",
    "For example, “Path to the Lighthouse”": "Например, «Тропа к маяку»",
    "BRANCH COLOR": "ЦВЕТ ВЕТКИ",
    "Choose a custom branch color": "Выбрать произвольный цвет ветки",
    "You can pick any shade": "Можно выбрать любой оттенок",
    "Choose a branch color": "Выберите цвет ветки",
    "The root branch cannot be deleted": "Основную ветку удалить нельзя",
    "Could not save the branch to disk. Check access to the data folder.": "Не удалось сохранить ветку на диск. Проверьте доступ к папке с данными.",
    "Unknown branch type.": "Неизвестный тип ветки.",
    "Unknown branch ending.": "Неизвестное окончание ветки.",
    "This ending is not available for this branch type.": "Это окончание недоступно для данного типа ветки.",
    "The main branch must remain a story branch.": "Основная ветка должна оставаться сюжетной.",
    "The main branch must end the story.": "Основная ветка должна завершать историю.",
    "BRANCH TYPE": "ТИП ВЕТКИ",
    "Story branch": "Сюжетная ветка",
    "Optional scene": "Необязательная сцена",
    "AFTER THE BRANCH ENDS": "ПОСЛЕ ОКОНЧАНИЯ ВЕТКИ",
    "Continue the common story": "Продолжить общую историю",
    "End the story": "Завершить историю",
    "Return to this choice": "Вернуться к этому выбору",
    "Continue the story after the choice": "Продолжить сюжет после выбора",
    "A side scene that can be skipped. If every branch at a choice is optional, the export adds a “Continue” option.": "Побочная сцена, которую можно пропустить. Если все ветки у выбора необязательные, экспорт добавляет пункт «Продолжить».",
    "Part of the plot. It continues the common story or ends the story.": "Часть сюжета. Продолжает общую историю или завершает её.",
    "OPTIONAL SCENE": "НЕОБЯЗАТЕЛЬНАЯ СЦЕНА",
    "STORY BRANCH": "СЮЖЕТНАЯ ВЕТКА",
    "The story ends here.": "История здесь заканчивается.",
    "The story returns to the choice in “{name}”.": "История возвращается к выбору в ветке «{name}».",
    "The story continues in “{name}” after the choice.": "История продолжится в ветке «{name}» после выбора.",
    # Character types and relationships
    "Unknown character type.": "Неизвестный тип персонажа.",
    "Trust maximum must be a whole number from 1 to {limit}.": "Максимум отношений должен быть целым числом от 1 до {limit}.",
    "Only one main character can be selected.": "Можно выбрать только одного главного героя.",
    "Branch conditions must be text or a number.": "Некорректные условия ветки.",
    "Each story character can be required only once.": "Каждого сюжетного персонажа можно указать в условиях только один раз.",
    "Choose a story character for the condition.": "Выберите сюжетного персонажа для условия.",
    "The required trust must be from 0 to {limit}.": "Требуемый уровень отношений должен быть от 0 до {limit}.",
    "The main branch cannot have entry conditions.": "У основной ветки не может быть условий входа.",
    "Message effects must be a mapping of characters to numbers.": "Эффекты сообщения должны задавать числа для персонажей.",
    "The player name prompt flag must be true or false.": "Флаг запроса имени игрока должен быть истинным или ложным.",
    "Create a main character before asking for the player’s name.": "Создайте главного героя, прежде чем запрашивать имя игрока.",
    "Relationship effects can only target story characters.": "Эффекты отношений могут относиться только к сюжетным персонажам.",
    "The relationship increase must be from 1 to {limit}.": "Прибавка отношений должна быть от 1 до {limit}.",
    "CHARACTER TYPE": "ТИП ПЕРСОНАЖА",
    "Character": "Персонаж",
    "Main hero": "Главный герой",
    "Story character": "Сюжетный персонаж",
    "Narrator, background character or another ordinary speaking role.": "Рассказчик, фоновый персонаж или другая обычная говорящая роль.",
    "The player's character. This name is only a placeholder for the editor; the player enters the real name at the marked message in the game.": "Персонаж игрока. Это имя — лишь заглушка для редактора; настоящее имя игрок вводит в отмеченном сообщении в игре.",
    "A story character. Relationship effects and branch conditions can use his or her trust level.": "Сюжетный персонаж. Его уровень отношений можно использовать в эффектах сообщений и условиях веток.",
    "MAXIMUM TRUST": "МАКСИМАЛЬНЫЙ УРОВЕНЬ ОТНОШЕНИЙ",
    "Maximum trust": "Максимальный уровень отношений",
    " Relationship effects ({effects}) and branch conditions ({conditions}) that use this character will be removed.": " Эффекты отношений ({effects}) и условия веток ({conditions}), использующие этого персонажа, будут удалены.",
    " The player-name prompt will be removed from {count} message(s).": " Запрос имени игрока будет удалён из сообщений: {count}.",
    "Message actions — RenPad": "Действия сообщения — RenPad",
    "MESSAGE ACTIONS": "ДЕЙСТВИЯ СООБЩЕНИЯ",
    "Relationships — RenPad": "Отношения — RenPad",
    "Relationships": "Отношения",
    "Relationships and player name": "Отношения и имя игрока",
    "Message: “{message}”": "Сообщение: «{message}»",
    "RELATIONSHIP EFFECTS": "ЭФФЕКТЫ ОТНОШЕНИЙ",
    "Add points after this message. 0 means no change.": "Прибавьте пункты после этого сообщения. 0 — без изменений.",
    "Relationship increase for {name}": "Прибавка отношений для {name}",
    "Relationship changes: {effects}": "Изменения отношений: {effects}",
    "No story characters yet. Create one to add relationship effects.": "Сюжетных персонажей пока нет. Создайте их, чтобы добавлять эффекты отношений.",
    "MAIN CHARACTER": "ГЛАВНЫЙ ГЕРОЙ",
    "Ask for the player's name after this message": "Запросить имя игрока после этого сообщения",
    "Add a command after this message": "Добавить команду после этого сообщения",
    "Player name input": "Выбор имени игрока",
    "Remove command": "Удалить команду",
    "Command: {command}": "Команда: {command}",
    "The player enters a name during the game. The placeholder “{name}” stays visible in the editor.": "Игрок вводит имя во время игры. Заглушка «{name}» остаётся видимой в редакторе.",
    "Increase value": "Увеличить значение",
    "Decrease value": "Уменьшить значение",
    "BRANCH AVAILABILITY": "ДОСТУПНОСТЬ ВЕТКИ",
    "The branch is available only when all checked requirements are met.": "Ветка доступна, только когда выполнены все отмеченные требования.",
    "Add story characters to set relationship requirements.": "Добавьте сюжетных персонажей, чтобы задать требования к отношениям.",
    "at least": "не менее",
    "RELATIONSHIPS": "ОТНОШЕНИЯ",
    "Open path": "Открытый путь",
    "Selected message: “{message}”": "Выбранное сообщение: «{message}»",
    "End of the open path: “{message}”": "Конец открытого пути: «{message}»",
    "The open path has no messages yet.": "На открытом пути пока нет сообщений.",
    "Open path: {branch}": "Открытый путь: {branch}",
    "No story characters yet. Mark characters as story characters to track relationships.": "Сюжетных персонажей пока нет. Отметьте персонажей как сюжетных, чтобы отслеживать отношения.",
    "Show where these relationship points come from": "Показать, откуда взялись эти отношения",
    "{name}: {value} of {maximum} relationship points": "{name}: {value} из {maximum} пунктов отношений",
    "Relationship level for {name}: {value} of {maximum}": "Уровень отношений для {name}: {value} из {maximum}",
    "Open the message “{message}” in branch “{branch}”": "Открыть сообщение «{message}» в ветке «{branch}»",
    "Outside the open path: {branches}": "Вне открытого пути: {branches}",
    "No points on this path yet.": "На этом пути пока нет прибавлений.",
    "Outside the open path:": "Вне открытого пути:",
    "Values are counted along the open branches in the editor.": "Значения считаются по открытым веткам в редакторе.",
    "Enter your name": "Введите имя",
    "Relationship variables for story characters.": "Переменные отношений для сюжетных персонажей.",
    "# Relationship variables for story characters.": "# Переменные отношений для сюжетных персонажей.",
    "# Requires the matching RenPad relationships .rpy file. Import both files into the project's game/ folder.": "# Нужен соответствующий файл отношений RenPad с расширением .rpy. Импортируйте оба файла в папку game/ проекта.",
    "No story characters.": "Сюжетных персонажей нет.",
    "Story (dialogue, branches, conditions)": "История (диалоги, ветки, условия)",
    "Characters and relationships (trust variables)": "Персонажи и отношения (переменные отношений)",
    "FILES TO EXPORT": "ФАЙЛЫ ДЛЯ ЭКСПОРТА",
    "The story uses relationship effects or conditions, so the characters and relationships file is required. Both .rpy files are exported together: import both into the project's game/ folder.": "История использует эффекты или условия отношений, поэтому файл персонажей и отношений обязателен. Оба файла .rpy экспортируются вместе: импортируйте оба в папку game/ проекта.",
    "When re-importing changed scripts, first delete the old RenPad-imported story and relationships .rpy files from the project. This applies only to RenPad imports, not to other project files.": "Перед повторным импортом изменённых сценариев удалите из проекта старые импортированные RenPad файлы истории и отношений (.rpy). Это касается только импортов RenPad, а не остальных файлов проекта.",
    "Save the relationships file": "Куда сохранять отношения",
    "Choose a different file for the relationships.": "Выберите другой файл для отношений.",
    "# Story export is disabled.": "# Экспорт истории отключён.",
    "# Characters and relationships export is disabled.": "# Экспорт персонажей и отношений отключён.",
    "# No story characters.": "# Сюжетных персонажей нет.",
    "Ren’Py story script preview": "Предпросмотр сценария истории Ren’Py",
    "Ren’Py relationships script preview": "Предпросмотр сценария отношений Ren’Py",
    "Some branches require more trust than the character maximum.": "Некоторые ветки требуют больше отношений, чем позволяет максимум персонажа.",
    "The maximum {maximum} is below the branch requirements: {branches}. Increase it so the branches can open.": "Максимум {maximum} ниже требований веток: {branches}. Увеличьте его, чтобы эти ветки могли открыться.",
    "The requirements are above the character maximum: {details}. The branch cannot be selected in a new playthrough.": "Требования выше максимума персонажа: {details}. В новом прохождении ветка не сможет открыться.",
    "Some messages in your story are never shown. Review the branch endings.": "В вашей истории есть сообщения, которые не показываются. Пересмотрите условия конца веток.",
    "Not shown: {messages}": "Не показываются: {messages}",
    "“{message}” — {branch}": "«{message}» — {branch}",
    "and {count} more": "и ещё {count}",
    "“{branch}”: {messages}": "«{branch}»: {messages}",
    "“{branch}” ({minimum})": "«{branch}» ({minimum})",
    "“{name}”: maximum {maximum}, but the branches require more — {requirements}": "«{name}»: максимум {maximum}, но ветки требуют больше — {requirements}",
    "{name}: required {minimum}, maximum {maximum}": "{name}: требуется {minimum}, максимум {maximum}",
    "Story": "История",
    "Characters and relationships": "Персонажи и отношения",
    "Files saved": "Файлы сохранены",
    "relationship variables: {count}": "переменных отношений: {count}",
    "Relationships and player name": "Отношения и имя игрока",
    # Main window toasts, menus and confirmations
    "Create a character first": "Сначала создайте персонажа",
    "Could not save the message to disk. Check access to the data folder.": "Не удалось сохранить сообщение на диск. Проверьте доступ к папке данных.",
    "Message sent and saved": "Сообщение отправлено и сохранено",
    "Could not save the edit to disk. Check access to the data folder.": "Не удалось сохранить изменение на диск. Проверьте доступ к папке данных.",
    "Changes saved": "Изменения сохранены",
    "Branch created and saved": "Ветка создана и сохранена",
    "Branch saved": "Ветка сохранена",
    "Configure branch…": "Настроить ветку…",
    "The branch “{name}” and its nested branches ({count} in total) will be deleted together with messages: {messages}. This action cannot be undone.": "Ветка «{name}» и вложенные в неё ветки ({count} всего) будут удалены вместе с сообщениями: {messages}. Это действие нельзя отменить.",
    "The branch “{name}” will be deleted together with messages: {messages}. This action cannot be undone.": "Ветка «{name}» будет удалена вместе с сообщениями: {messages}. Это действие нельзя отменить.",
    "Could not delete the branch: data could not be written to disk.": "Не удалось удалить ветку: данные не записались на диск.",
    "Deleted: {branches}, {messages}": "Удалено: {branches}, {messages}",
    "Ren’Py script saved": "Сценарий Ren’Py сохранён",
    "Close the Characters window before changing the language.": "Закройте окно «Персонажи», чтобы сменить язык.",
    "Language changed, but the preference could not be saved.": "Язык изменён, но настройку не удалось сохранить.",
    "Language changed to {language}.": "Язык изменён на {language}.",
    "Switch to dark theme": "Переключить на тёмную тему",
    "Switch to light theme": "Переключить на светлую тему",
    "Close the Characters window before changing the theme.": "Закройте окно «Персонажи» перед сменой темы.",
    "Theme changed, but the preference could not be saved.": "Тема изменена, но настройку не удалось сохранить.",
    "Dark theme enabled": "Включена тёмная тема",
    "Light theme enabled": "Включена светлая тема",
    # Ren'Py import window
    "IMPORT INTO REN’PY": "ИМПОРТ В REN’PY",
    "Text and branches — into .rpy": "Текст и ветки — в .rpy",
    "Story and relationships — into .rpy": "История и отношения — в .rpy",
    "Only characters, dialogue and choices are transferred. Backgrounds, images and sound are not added to the script.": "Будут перенесены только персонажи, реплики и выборы. Фоны, изображения и звук в сценарий не добавляются.",
    "Characters, relationships, dialogue and choices are transferred. Backgrounds, images and sound are not added to the script.": "Будут перенесены персонажи, отношения, реплики и выборы. Фоны, изображения и звук в сценарий не добавляются.",
    "Add label start (for a new project)": "Добавить label start (для нового проекта)",
    "PREVIEW .RPY": "ПРЕДПРОСМОТР .RPY",
    "characters · text · branches": "персонажи · текст · ветки",
    "story · characters · relationships": "история · персонажи · отношения",
    "Ren’Py script preview": "Предпросмотр сценария Ren’Py",
    "The full text of the future .rpy. You can select and copy it.": "Полный текст будущего .rpy. Его можно выделить и скопировать.",
    "Fix characters": "Исправить персонажей",
    "Script saved": "Сценарий сохранён",
    "Save .rpy…": "Сохранить .rpy…",
    "Save again": "Сохранить ещё раз",
    "Save Ren’Py script": "Сохранить сценарий Ren’Py",
    "Ren’Py script (*.rpy)": "Сценарий Ren’Py (*.rpy)",
    "Could not save .rpy: {error}": "Не удалось сохранить .rpy: {error}",
    "# Export is not possible yet.": "# Экспорт пока невозможен.",
    "# Fix the character roles:": "# Исправьте роли персонажей:",
    "The script cannot be built yet. Fix the character roles — the generator builds renpad_char_<role> define names from them:": "Сценарий пока нельзя собрать. Исправьте роли персонажей — из них генератор строит имена define renpad_char_<role>:",
    "…and {problems} more. The full list is in the preview above.": "…и ещё {problems}. Полный список — в предпросмотре выше.",
    "You can put the file into the game/ folder of a new Ren’Py project and run it. Labels are prefixed with renpad_ so they do not clash with your script.": "Файл можно положить в папку game/ нового проекта Ren’Py и запустить. Метки получают префикс renpad_, чтобы не пересекаться с вашим сценарием.",
    "label start is not added. To run the story from an existing project, use jump renpad_root or call renpad_root.": "label start не добавляется. Чтобы запустить историю из существующего проекта, вызовите jump renpad_root или call renpad_root.",
    # Ren'Py generator
    "The script cannot be built yet:": "Сценарий пока нельзя собрать:",
    "“{name}”: role “{role}” is invalid. {reason}": "«{name}»: роль «{role}» не подходит. {reason}",
    "The role “{role}” is already used by characters “{first}” and “{name}”. Roles must be unique.": "Роль «{role}» уже используется персонажами «{first}» и «{name}». Роли должны быть уникальными.",
    "Author": "Автор",
    "# Generated by RenPad.": "# Сгенерировано приложением RenPad.",
    "# Only characters, text and branches: no backgrounds, images or audio.": "# Только персонажи, текст и ветки: без фонов, изображений и звука.",
    "# Relationship-locked choices stay visible but disabled.": "# Варианты, закрытые отношениями, остаются видимыми, но отключёнными.",
    "# Characters": "# Персонажи",
    "# No active characters.": "# Активных персонажей нет.",
    "# Story": "# История",
    "# No messages in the story yet.": "# В истории пока нет сообщений.",
    "# Branch: {title}": "# Ветка: {title}",
    "# Branch": "# Ветка",
    # Storage validation
    "Color must be in #RRGGBB format.": "Цвет должен быть записан в формате #RRGGBB.",
    "The “{field}” field must be text.": "Поле «{field}» должно быть текстом.",
    "Fill in the “{field}” field.": "Заполните поле «{field}».",
    "The “{field}” field must not be longer than {max_length} characters.": "Поле «{field}» не должно быть длиннее {max_length} символов.",
    "Name": "Имя",
    "The role or caption must be text.": "Поле «Роль или подпись» должно быть текстом.",
    "Enter a role or caption — the generator uses it in renpad_char_<role>. For example: iskra, guide_2.": "Укажите роль или подпись — генератор использует её в имени renpad_char_<role>. Например: iskra, guide_2.",
    "The role or caption must not be longer than {max_length} characters.": "Роль или подпись не должна быть длиннее {max_length} символов.",
    "The role or caption is the Latin part of the generated define name: use only Latin letters, digits and “_”, starting with a letter or “_”. Cyrillic characters and spaces are not allowed. For example: iskra, guide_2.": "Роль или подпись — латинская часть генерируемого имени define: только латинские буквы, цифры и «_», начиная с буквы или «_». Кириллица и пробелы не подходят. Например: iskra, guide_2.",
    "The name “{name}” is reserved by Python or Ren’Py. Choose another role name.": "Имя «{name}» занято служебным словом Python или Ren’Py. Выберите другое имя для роли.",
    "Names starting with “renpad_” are reserved for RenPad’s generated code.": "Имена, начинающиеся с «renpad_», зарезервированы для генерируемого кода RenPad.",
    "Character not found. They may have been deleted.": "Персонаж не найден. Возможно, он уже удалён.",
    "Branch not found.": "Ветка не найдена.",
    "Message not found.": "Сообщение не найдено.",
    "The source message was not found in the parent branch.": "Исходное сообщение не найдено в родительской ветке.",
    "A cycle was found in the branch tree.": "Обнаружен цикл в дереве веток.",
    "Branch {number}": "Ветка {number}",
    "Choose one of the suggested glyphs.": "Выберите один из предложенных значков.",
    "A character named “{name}” already exists.": "Персонаж с именем «{name}» уже существует.",
    "A branch named “{name}” already exists.": "Ветка с названием «{name}» уже существует.",
    "The root branch cannot be deleted — it can only be renamed.": "Основную ветку удалить нельзя — её можно только переименовать.",
    "Message text must be a string.": "Текст сообщения должен быть строкой.",
    "A message cannot be empty.": "Сообщение не может быть пустым.",
    "The role “{role}” is already used by character “{name}”. All character roles must be unique.": "Роль «{role}» уже используется персонажем «{name}». Роли всех персонажей должны быть уникальными.",
    # Dates
    "today, {time}": "сегодня, {time}",
    "{day} {month}, {time}": "{day} {month}, {time}",
    "{day} {month} {year}, {time}": "{day} {month} {year}, {time}",
    # Glyph and palette names
    "Spark": "Искра",
    "Leaf": "Лист",
    "Feather": "Перо",
    "Star": "Звезда",
    "Moon": "Луна",
    "Coral": "Коралл",
    "Sea": "Море",
    "Sage": "Шалфей",
    "Lavender": "Лаванда",
    "Amber": "Янтарь",
    "Rose": "Роза",
    "Sky": "Небо",
    "Graphite": "Графит",
    "Terracotta": "Терракота",
    "Olive": "Олива",
    "Indigo": "Индиго",
    "Cherry": "Вишня",
    "Pine": "Хвоя",
    "Cocoa": "Какао",
}
