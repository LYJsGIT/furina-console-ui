"""Offline UI checks. Render Qt widgets only, never the user's screen."""
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView

PAGES = (("home", 0), ("mic", 6), ("palette", 1), ("speaker", 5),
         ("chip", 3), ("person", 4), ("shirt", 2), ("bubble", 7),
         ("keys", 8), ("qq", 9), ("games", 11), ("about", 10))


def verify(app, w, gallery):
    if not __debug__:
        raise RuntimeError("Run without -O to enable the assertions")
    errors = []
    old_hook = sys.excepthook

    def capture(*exc):
        errors.append(exc)
        old_hook(*exc)

    def tick():
        for _ in range(4):
            app.processEvents()
        assert not errors, "Qt callback failed"

    sys.excepthook = capture
    try:
        assert w.nav.count() == w.stack.count() == len(PAGES)
        assert not w._qq_active and not w.pet.movie and not w.tray.isVisible()
        assert not w.chat_api.key.isEnabled() and not w.tts.key.isEnabled()
        if gallery:
            gallery.mkdir(parents=True, exist_ok=True)
        for width, height in ((780, 520), (980, 734)):
            w.resize(width, height)
            tick()
            assert w.size() == QSize(width, height)
            for row, (name, page) in enumerate(PAGES):
                item = w.nav.item(row)
                assert item.data(Qt.UserRole) == name
                assert item.data(w.nav.PAGE_ROLE) == page
                assert not item.icon().isNull()
                w.nav.scrollToItem(item, QAbstractItemView.EnsureVisible)
                tick()
                center = w.nav.visualItemRect(item).center()
                assert w.nav.viewport().rect().contains(center)
                QTest.mouseClick(w.nav.viewport(), Qt.LeftButton, Qt.NoModifier, center)
                tick()
                assert w.stack.currentIndex() == w.nav.currentRow() == page
                assert w.stack.currentWidget().sc.horizontalScrollBar().maximum() == 0, (name, w.stack.currentWidget().sc.horizontalScrollBar().maximum())
                if gallery and width == 980:
                    w.stack.currentWidget().sc.verticalScrollBar().setValue(0)
                    tick()
                    assert w.grab().save(str(gallery / f"{row+1:02d}-{name}.png"))
            print(f"PASS 12 pages @ {width}x{height}")

        w.goto_chat()
        w.edit.setPlainText("示例草稿")
        w.jump(3)
        w.goto_chat()
        assert w.edit.toPlainText() == "示例草稿"
        w.send()
        assert not w.edit.toPlainText() and "离线示例" in w.transcript.toPlainText()
        w.jump(4)
        w.persona.setPlainText("演示人设")
        w.background.setPlainText("演示背景")
        w.save_persona_btn.click()
        tick()
        assert w.store.data["persona"] == "演示人设"
        assert w.role_desk.book.background != "演示背景"
        w.save_background_btn.click()
        tick()
        assert w.role_desk.book.background == "演示背景"
        w.role_desk.note.setText("我是临时测试手记")
        w.role_desk.add()
        assert len(w.role_desk.book.notes()) == 1

        w.switch("look-march")
        assert w.store.data["skin"] == "look-march"
        w.alpha.set_value(0)
        assert w.apply_visual() and w.store.data["opacity"] == 0
        w.restore()
        assert w.store.data["opacity"] == 100 and w.store.data["size"] == 360

        w.jump(9)
        w.qq_group.group.button(1).click()
        tick()
        assert w._social_policy.mode == "mention"
        w.qq_group_voice.setChecked(True)
        w.qq_remember_groups.setChecked(True)
        w.reaction_group.setChecked(True)
        w.qq_start.click()
        tick()
        assert w._social_policy.voice and w._social_policy.groups
        assert w._reaction_options.group and not w._qq_active and not w._qq_job
        assert not w._qq_bridge.running and not w.qq_voice.isChecked()
        w.jump(11)
        assert len(w.games.forms) == 4
        w.games.batch("all")
        assert w.games.dirty()
        w.games.save()
        tick()
        assert not w.games.dirty() and w.games.path.is_file()
        assert w.games.path.parent == Path(w.store.folder)
        assert not any(m in sys.modules for m in ("torch", "onnxruntime", "sounddevice", "aiohttp"))
        w.exit_btn.click()
        tick()
        assert w.shutdown
        print("PASS draft, offline reply, role editors, note, skin, opacity, QQ, game plan, exit")
    finally:
        sys.excepthook = old_hook
