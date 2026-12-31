"""Offline UI checks. Render Qt widgets only, never the user's screen."""
import asyncio
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView

from console_ports import UnavailableConsolePorts

# Sidebar display order vs stable stack indices:
# Original 12 pages keep exact stack indices 0..11; new pages append at 12..14;
# "about" (声明) remains the final item in the left sidebar.
PAGES = (
    ("home", 0),
    ("mic", 6),
    ("palette", 1),
    ("speaker", 5),
    ("chip", 3),
    ("person", 4),
    ("shirt", 2),
    ("bubble", 7),
    ("keys", 8),
    ("qq", 9),
    ("companion", 12),
    ("tasks", 13),
    ("games", 11),
    ("system", 14),
    ("about", 10),
)


def verify(app, w, gallery):
    if not __debug__:
        raise RuntimeError("Run without -O to enable the assertions")
    errors = []
    old_hook = sys.excepthook

    def capture(*exc):
        errors.append(exc)
        old_hook(*exc)

    def tick(rounds=4):
        for _ in range(rounds):
            app.processEvents()
            if not w.loop.is_running():
                w.loop.call_soon(w.loop.stop)
                w.loop.run_forever()
        assert not errors, "Qt callback failed"

    sys.excepthook = capture
    try:
        expected_groups = ("home", "look", "audio", "ai", "social", "work", "sys")
        assert w.nav.count() == len(expected_groups) == 7
        assert w.stack.count() == len(PAGES) == 15
        assert w.nav.item(w.nav.count() - 1).data(Qt.UserRole) == "sys"
        assert not w._qq_active and not w.pet.movie and not w.tray.isVisible()
        assert not w.chat_api.key.isEnabled() and not w.tts.key.isEnabled()
        if gallery:
            gallery.mkdir(parents=True, exist_ok=True)
        for width, height in ((780, 520), (980, 734)):
            w.resize(width, height)
            tick()
            assert w.size() == QSize(width, height)
            for grp_idx, gid in enumerate(expected_groups):
                item = w.nav.item(grp_idx)
                assert item.data(Qt.UserRole) == gid
                assert not item.icon().isNull()
                w.nav.scrollToItem(item, QAbstractItemView.EnsureVisible)
                tick()
                center = w.nav.visualItemRect(item).center()
                assert w.nav.viewport().rect().contains(center)
                QTest.mouseClick(w.nav.viewport(), Qt.LeftButton, Qt.NoModifier, center)
                tick()
                assert w.stack.currentIndex() == w.nav.currentRow()
            for row_idx, (name, page) in enumerate(PAGES):
                group_item = w.nav.links[page]
                assert group_item is not None
                w.nav.scrollToItem(group_item, QAbstractItemView.EnsureVisible)
                tick()
                center = w.nav.visualItemRect(group_item).center()
                QTest.mouseClick(w.nav.viewport(), Qt.LeftButton, Qt.NoModifier, center)
                tick()
                cur_widget = w.stack.currentWidget()
                tabs = getattr(cur_widget, "group_tab_buttons", {})
                if name in tabs and w.stack.currentIndex() != page:
                    QTest.mouseClick(tabs[name], Qt.LeftButton)
                    tick()
                assert w.stack.currentIndex() == w.nav.currentRow() == page, (name, page, w.stack.currentIndex())
                hbar = w.stack.currentWidget().sc.horizontalScrollBar().maximum()
                assert hbar == 0, (name, width, height, hbar)
                if gallery and width == 980:
                    w.stack.currentWidget().sc.verticalScrollBar().setValue(0)
                    tick()
                    assert w.grab().save(str(gallery / f"{row_idx+1:02d}-{name}.png"))
            print(f"PASS 7 groups / 15 pages @ {width}x{height}")

        # --- Original 12-page regression checks ---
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

        # --- New r3.15 Round-1 adapter & 3 new pages checks ---
        # 1) Normal scenario across all 8 Round-1 groups
        w.mock_ports.scenario = "normal"
        w.jump(0)
        w.rt_refresh_btn.click()
        tick()
        assert "离线预览" in w.runtime_phase.text()
        w.rt_settings_patch_btn.click()
        tick()
        assert "已应用" in w.runtime_phase.text()
        w.rt_stop_btn.click()
        tick()
        assert "等待确认" in w.runtime_phase.text()

        # Group 2: preset catalog, preview, switch + rollback
        w.jump(2)
        w.preset_catalog_btn.click()
        tick()
        w.preset_combo.setCurrentIndex(1)
        w.preset_preview_btn.click()
        tick()
        assert w.preset_switch_btn.isEnabled()
        w.preset_switch_btn.click()
        tick()
        assert "已应用" in w.preset_phase.text()

        # Broken preset -> missing resources disables switch
        w.preset_combo.setCurrentIndex(2)
        w.preset_preview_btn.click()
        tick()
        assert not w.preset_switch_btn.isEnabled()

        # Group 3 & 4: audio devices, stt probe, audio test, voices list
        w.jump(6)
        w.audio_refresh_btn.click()
        tick()
        assert w.mic_device_combo.count() >= 2
        w.stt_probe_btn.click()
        tick()
        assert "已完成" in w.stt_phase.text()
        w.audio_rec_btn.click()
        tick()
        assert w.mic_level.value() > 0

        w.jump(5)
        w.voices_refresh_btn.click()
        tick()
        assert "已完成" in w.voice_catalog_phase.text()

        # Group 5: QQ binding status, confirm, revoke, notify policy, outbox
        w.jump(9)
        w.qq_bind_status_btn.click()
        tick()
        assert "已登录未接收" in w.qq_layer_recv.text()
        w.qq_bind_confirm_btn.click()
        tick()
        assert "已应用" in w.qq_bind_phase.text()
        w.qq_policy_save_btn.click()
        tick()
        assert "已保存" in w.qq_bind_phase.text()
        w.qq_outbox_btn.click()
        tick()
        assert "部分完成" in w.qq_bind_phase.text()
        w.qq_bind_revoke_btn.click()
        tick()
        assert "已撤权" in w.qq_bind_phase.text()

        # Group 6: New page 13 (tasks) - emergency stop, assistants, tasks, draft
        w.jump(13)
        w.asst_refresh_btn.click()
        tick()
        assert "DSH" in w.asst_detail.text()
        w.task_list_btn.click()
        tick()
        w.task_read_btn.click()
        tick()
        assert "执行中" in w.task_phase.text()
        w.task_cancel_btn.click()
        tick()
        assert "取消中" in w.task_phase.text()
        w.estop_activate_btn.click()
        tick()
        assert w._emergency_active and w.estop_release_btn.isEnabled()
        w.estop_release_btn.click()
        tick()
        assert not w._emergency_active
        w.tasks_tabs.setCurrentIndex(1)
        tick()
        w.draft_src.setPlainText("请帮我整理一下今天的会议要点。")
        w.draft_gen_btn.click()
        tick()
        assert "本地草稿" in w.draft_out.toPlainText()
        w.tasks_tabs.setCurrentIndex(0)

        # Group 7: Game daily backend sync & progress
        w.jump(11)
        w.daily_read_btn.click()
        tick()
        w.daily_save_btn.click()
        tick()
        assert "已保存" in w.daily_phase.text()
        w.daily_progress_btn.click()
        tick()
        assert "部分完成" in w.daily_phase.text()

        # Group 8: New page 14 (system) - autostart & diagnostics
        w.jump(14)
        w.autostart_toggle.setChecked(True)
        w.autostart_apply_btn.click()
        tick()
        assert "已应用" in w.autostart_phase.text()
        w.diag_refresh_btn.click()
        tick()
        assert w.diag_vals["cpu_percent"].text() != "未知"

        # New page 12 (companion) sub-tabs check
        w.jump(12)
        w.companion_tabs.setCurrentIndex(1)
        tick()
        assert w.companion_stack.currentIndex() == 1
        w.companion_tabs.setCurrentIndex(0)
        tick()

        # 2) Scenario matrix: unconfigured, offline, denied, conflict (keeps draft), timeout (unknown), rollback
        w.jump(0)
        w.edit.setPlainText("冲突与超时必须保留的草稿")
        for sc, expected_word in (
            ("unconfigured", "未配置"),
            ("offline", "服务离线"),
            ("denied", "无权限"),
            ("conflict", "保存冲突"),
            ("timeout", "结果未知"),
        ):
            w.mock_ports.scenario = sc
            w.rt_settings_patch_btn.click()
            tick()
            assert expected_word in w.runtime_phase.text(), (sc, w.runtime_phase.text())
            assert w.edit.toPlainText() == "冲突与超时必须保留的草稿"

        # Rollback scenario on preset switch
        w.mock_ports.scenario = "rollback"
        w.jump(2)
        w._preset_switch()
        tick()
        assert "失败" in w.preset_phase.text() and "回退" in w.preset_detail.text()

        # Stale callback guard: start slow switch, bump role scope before completion -> callback dropped
        w.mock_ports.scenario = "normal"
        w.mock_ports.delay_seconds = 0.05
        before_dropped = w.port_runner.dropped_callbacks
        w._preset_switch()
        w.port_runner.bump("role")
        w.loop.run_until_complete(asyncio.sleep(0.08))
        tick()
        w.mock_ports.delay_seconds = 0.0
        assert w.port_runner.dropped_callbacks > before_dropped

        # Daily mode default UnavailableConsolePorts always returns offline
        daily_ports = UnavailableConsolePorts()
        res = w.loop.run_until_complete(daily_ports.runtime.status_get())
        assert res["phase"] == "offline" and not daily_ports.is_mock

        # Reset edit before exit
        w.edit.clear()
        w.exit_btn.click()
        tick()
        assert w.shutdown
        print("PASS 12-page regression + 3 new pages + Round-1 30-op mock scenarios + stale-callback guard")
    finally:
        sys.excepthook = old_hook
