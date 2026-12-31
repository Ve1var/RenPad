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
from .i18n import load_language, set_language, tr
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
        description="Branching dialogues with characters. Every change is saved automatically.",
    )
    parser.add_argument(
        "--data-dir",
        metavar="DIR",
        help="Folder for data.json (default: the user's system data folder).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Open the demo story in a demo subfolder without mixing it with the main data.",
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
    app.setPalette(theme.application_palette())
    app.setFont(theme.make_font(13))
    app.setStyleSheet(theme.APP_QSS)
    app.setWindowIcon(app_icon())
    return app


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    base_dir = (
        Path(args.data_dir).expanduser().resolve() if args.data_dir else default_data_dir()
    )
    data_dir = base_dir / "demo" if args.demo else base_dir
    set_language(load_language(data_dir))
    theme.set_theme(theme.load_theme(data_dir))
    app = create_application()
    first_run = not (data_dir / "data.json").exists()
    try:
        store = Store(data_dir, seed_if_new=True, recover=True)
        if args.demo and first_run and store.recovered_from is None:
            populate_demo(store)
    except OSError as exc:
        QMessageBox.critical(
            None,
            "RenPad",
            tr(
                "Could not open the data folder:\n{folder}\n\n{error}\n\n"
                "Try launching the app with --data-dir pointing to an accessible folder.",
                folder=data_dir,
                error=exc,
            ),
        )
        return 1

    window = MainWindow(store)
    window.show()

    if store.recovered_from is not None:
        backup = store.recovered_from

        def show_recovery_notice() -> None:
            ChoiceDialog.ask(
                window,
                tr("Data file recovered"),
                tr(
                    "The previous data.json could not be read, so the app started a new "
                    "workspace. A damaged copy was saved next to it:\n{backup}",
                    backup=backup.name,
                ),
                confirm_text=tr("Got it"),
                cancel_text=None,
                icon_name="info",
            )

        QTimer.singleShot(180, show_recovery_notice)
    return app.exec_()
