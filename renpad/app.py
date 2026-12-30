"""Точка входа в настольное приложение RenPad."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication, QMessageBox

from . import __author__, __version__
from . import theme
from .demo import populate_demo
from .dialogs import ChoiceDialog
from .icons import app_icon
from .main_window import MainWindow
from .storage import Store


def default_data_dir() -> Path:
    override = os.environ.get("RENPAD_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        return base / "RenPad"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "RenPad"
    base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return base / "renpad"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="RenPad",
        description="Ветвящиеся диалоги с персонажами. Все изменения сохраняются автоматически.",
    )
    parser.add_argument(
        "--data-dir",
        metavar="ПАПКА",
        help="Папка для data.json (по умолчанию — системная папка данных пользователя).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Открыть демонстрационную историю в подпапке demo, не смешивая её с основными данными.",
    )
    parser.add_argument("--version", action="version", version=f"RenPad {__version__}")
    return parser


def create_application() -> QApplication:
    app = QApplication.instance()
    if app is not None:
        return app
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("RenPad")
    app.setApplicationDisplayName("RenPad")
    app.setOrganizationName(__author__)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    app.setFont(theme.make_font(13))
    app.setStyleSheet(theme.APP_QSS)
    app.setWindowIcon(app_icon())
    return app


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    app = create_application()

    base_dir = (
        Path(args.data_dir).expanduser().resolve() if args.data_dir else default_data_dir()
    )
    data_dir = base_dir / "demo" if args.demo else base_dir
    first_run = not (data_dir / "data.json").exists()
    try:
        store = Store(data_dir, seed_if_new=True, recover=True)
        if args.demo and first_run and store.recovered_from is None:
            populate_demo(store)
    except OSError as exc:
        QMessageBox.critical(
            None,
            "RenPad",
            "Не удалось открыть папку с данными:\n"
            f"{data_dir}\n\n{exc}\n\n"
            "Попробуйте запустить приложение с параметром --data-dir, указав доступную папку.",
        )
        return 1

    window = MainWindow(store)
    window.show()

    if store.recovered_from is not None:
        backup = store.recovered_from

        def show_recovery_notice() -> None:
            ChoiceDialog.ask(
                window,
                "Файл данных восстановлен",
                "Прежний файл data.json не удалось прочитать, поэтому приложение начало "
                "новое пространство. Повреждённая копия сохранена рядом:\n"
                f"{backup.name}",
                confirm_text="Понятно",
                cancel_text=None,
                icon_name="info",
            )

        QTimer.singleShot(180, show_recovery_notice)
    return app.exec_()
