"""Пересобрать скриншоты для README из демонстрационных данных.

Запуск из корня проекта: python tools/make_screenshots.py
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault(
        "QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")
    )

from PyQt5.QtTest import QTest  # noqa: E402

from branchtalk.app import create_application  # noqa: E402
from branchtalk.demo import populate_demo  # noqa: E402
from branchtalk.dialogs import CharacterDialog  # noqa: E402
from branchtalk.main_window import MainWindow  # noqa: E402
from branchtalk.rpy_dialog import RpyExportDialog  # noqa: E402
from branchtalk.storage import Store  # noqa: E402


def main() -> int:
    app = create_application()
    temp_dir = ROOT / ".screenshots-tmp"
    shutil.rmtree(temp_dir, ignore_errors=True)
    temp_dir.mkdir(parents=True)
    shots = ROOT / "docs" / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)

    store = Store(temp_dir, seed_if_new=True)
    populate_demo(store)

    window = MainWindow(store)
    window.resize(1440, 960)
    window.show()
    QTest.qWait(220)

    lighthouse = next(b for b in store.branches if b.name == "Тропа к маяку")
    window.select_branch(lighthouse.id)
    QTest.qWait(240)
    window.chat.scroll.verticalScrollBar().setValue(0)
    QTest.qWait(120)
    window.grab().save(str(shots / "main.png"))

    voice = next(b for b in store.branches if b.name == "Голос за дверью")
    window.select_branch(voice.id)
    QTest.qWait(260)
    window.grab().save(str(shots / "branch-nested.png"))

    exporter = RpyExportDialog(store, window)
    exporter.show()
    QTest.qWait(180)
    exporter.grab().save(str(shots / "rpy-export.png"))
    exporter.reject()
    exporter.close()
    QTest.qWait(40)

    characters = CharacterDialog(store)
    characters.show()
    QTest.qWait(180)
    characters.grab().save(str(shots / "characters.png"))
    characters._dirty = False
    characters.close()
    window.close()
    QTest.qWait(60)
    shutil.rmtree(temp_dir, ignore_errors=True)
    print("Screenshots saved to", shots)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
