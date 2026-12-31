"""Run the twelve original console screens in an isolated preview process."""
import argparse
import asyncio
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
CONSOLE = ROOT / "work" / "orchestration" / "console"
UI = CONSOLE / "classic_taskbar_0101"


def main():
    parser = argparse.ArgumentParser(description="芙宁娜桌宠控制台 · 离线预览")
    parser.add_argument("--check", action="store_true", help="离屏检查 15 页与基本交互")
    parser.add_argument("--gallery", action="store_true", help="离屏生成 docs/screens 页面截图并检查")
    parser.add_argument("--page", type=int, choices=range(1, 16), default=1,
                        help="按侧栏顺序打开指定页面，默认为第 1 页")
    args = parser.parse_args()
    checks = args.check or args.gallery
    if checks:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path[:0] = [str(ROOT / "preview_support"), str(UI), str(CONSOLE)]
    with tempfile.TemporaryDirectory(prefix="furina-ui-") as directory:
        os.environ["LOCALAPPDATA"] = directory
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QFontDatabase
        from PySide6.QtWidgets import QApplication
        from api_backend import Store
        from legacy_ui import QSS
        from preview_local_looks import LocalLooks, reviewed
        from window import PreviewWindow

        app = QApplication([])
        for face in ("msyh.ttc", "msyhbd.ttc"):
            path = Path(os.environ.get("WINDIR", directory)) / "Fonts" / face
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
        app.setStyleSheet(QSS)
        app.setQuitOnLastWindowClosed(False)
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        timer = QTimer()
        try:
            window = PreviewWindow(Store(directory), loop, LocalLooks(directory), reviewed()[1])
            window.nav.setCurrentRow(window.nav.item(args.page - 1).data(window.nav.PAGE_ROLE))
            window.show()
            if checks:
                from check_preview import verify
                verify(app, window, ROOT / "docs" / "screens" if args.gallery else None)
                return 0

            def pump():
                if not loop.is_running():
                    loop.call_soon(loop.stop)
                    loop.run_forever()

            timer.timeout.connect(pump)
            timer.start(20)
            return app.exec()
        finally:
            timer.stop()
            pending = list(asyncio.all_tasks(loop))
            for task in pending:
                task.cancel()
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            loop.run_until_complete(loop.shutdown_asyncgens())
            loop.close()
            asyncio.set_event_loop(None)


if __name__ == "__main__":
    raise SystemExit(main())
