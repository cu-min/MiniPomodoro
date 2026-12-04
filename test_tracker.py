from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from storage import Storage
from tracker import FocusTracker, WorkState, elapsed_tick_seconds, get_windows_idle_seconds


class FakeClock:
    def __init__(self, start_mono: float = 100.0, start_dt: datetime | None = None) -> None:
        self.mono = start_mono
        self.dt = start_dt or datetime(2026, 12, 4, 14, 0, 0)

    def advance(self, seconds: float) -> None:
        self.mono += seconds
        self.dt += timedelta(seconds=seconds)


class TestFocusTracker(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.storage = Storage(Path(self.tmp.name) / "data.json")
        self.clock = FakeClock()
        self.idle_sec = 0.0

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def make_tracker(self) -> FocusTracker:
        return FocusTracker(
            storage=self.storage,
            idle_provider=lambda: self.idle_sec,
            now_provider=lambda: self.clock.mono,
            date_provider=lambda: self.clock.dt,
        )

    def test_defaults_and_active_work_accumulation(self) -> None:
        t = self.make_tracker()
        self.assertEqual(t.data.idle_minutes, 5)
        self.assertEqual(t.data.break_minutes, 10)
        self.assertEqual(t.state, WorkState.WORKING)

        for _ in range(10):
            self.clock.advance(1.0)
            self.idle_sec = 0.5
            t.tick()

        self.assertEqual(t.today_seconds, 10)
        self.assertEqual(t.week_seconds, 10)

    def test_reading_pause_flushes_on_resume_but_drops_when_away(self) -> None:
        t = self.make_tracker()

        # 120s without input (< 300s threshold) -> buffered in pending_seconds
        for _ in range(120):
            self.clock.advance(1.0)
            self.idle_sec += 1.0
            t.tick()
        self.assertEqual(t.state, WorkState.WORKING)
        self.assertLess(t.today_seconds, 120)

        # User moves mouse at 120s -> reading pause commits in full
        self.clock.advance(1.0)
        self.idle_sec = 0.0
        t.tick()
        self.assertEqual(t.today_seconds, 121)

        # Now user walks away: hits 300s idle -> pending tail discarded, transitions to AWAY
        before_away = t.today_seconds
        for _ in range(310):
            self.clock.advance(1.0)
            self.idle_sec += 1.0
            t.tick()
        self.assertEqual(t.state, WorkState.AWAY)
        # Only the first < grace_seconds (45s) could have been counted live; rest was dropped
        self.assertLessEqual(t.today_seconds - before_away, 46)

        # Stay away another 600s -> zero seconds added
        frozen = t.today_seconds
        for _ in range(600):
            self.clock.advance(1.0)
            self.idle_sec += 1.0
            t.tick()
        self.assertEqual(t.today_seconds, frozen)

        # Return to PC -> back to WORKING
        self.clock.advance(1.0)
        self.idle_sec = 0.0
        t.tick()
        self.assertEqual(t.state, WorkState.WORKING)
        self.assertEqual(t.today_seconds, frozen + 1)

    def test_sleep_jump_is_not_counted(self) -> None:
        t = self.make_tracker()
        self.clock.advance(1.0)
        t.tick()
        self.assertEqual(t.today_seconds, 1)

        # Simulate 2-hour PC sleep
        self.clock.advance(7200.0)
        self.idle_sec = 0.0
        t.tick()
        self.assertEqual(t.today_seconds, 1)

    def test_midnight_rollover_and_weekly_breakdown(self) -> None:
        self.clock.dt = datetime(2026, 12, 4, 23, 59, 55)  # Friday
        t = self.make_tracker()
        for _ in range(4):
            self.clock.advance(1.0)
            t.tick()
        self.assertEqual(t.today_seconds, 4)

        # Cross midnight into Saturday (3s elapsed into the new day)
        self.clock.advance(3.0)
        t.tick()
        self.assertEqual(t.current_day, "2026-12-05")
        self.assertEqual(t.today_seconds, 3)
        self.assertEqual(t.week_seconds, 7)

        breakdown = t.week_breakdown()
        self.assertEqual(len(breakdown), 7)
        self.assertEqual(breakdown[4][0], "五")
        self.assertEqual(breakdown[4][1], 4)
        self.assertEqual(breakdown[5][1], 3)
        self.assertTrue(breakdown[5][2])  # Saturday is today

    def test_break_countdown_silent_completion(self) -> None:
        t = self.make_tracker()
        t.start_break()
        self.assertEqual(t.state, WorkState.RESTING)
        self.assertEqual(t.break_remaining_seconds, 600)

        for _ in range(599):
            self.clock.advance(1.0)
            t.tick()
        self.assertEqual(t.state, WorkState.RESTING)
        self.assertEqual(t.break_remaining_seconds, 1)
        self.assertEqual(t.today_seconds, 0)

        self.clock.advance(1.0)
        t.tick()
        self.assertEqual(t.state, WorkState.WORKING)
        self.assertEqual(t.break_remaining_seconds, 0)
        self.assertIn("休息结束", t.status_notice)

    def test_persistence_roundtrip(self) -> None:
        t = self.make_tracker()
        t.set_thresholds(7, 15)
        for _ in range(5):
            self.clock.advance(1.0)
            t.tick()
        t.save()

        t2 = self.make_tracker()
        self.assertEqual(t2.data.idle_minutes, 7)
        self.assertEqual(t2.data.break_minutes, 15)
        self.assertEqual(t2.today_seconds, 5)

    def test_windows_tick_wraparound_and_idle_api(self) -> None:
        # 49.7-day 32-bit GetTickCount wraparound: 0xFFFF_F000 -> 0x0000_0388 = 5000ms
        self.assertAlmostEqual(elapsed_tick_seconds(0x00000388, 0xFFFFF000), 5.0, places=3)
        idle = get_windows_idle_seconds()
        self.assertIsInstance(idle, float)
        self.assertGreaterEqual(idle, 0.0)

    def test_hourly_breakdown_tracking_and_persistence(self) -> None:
        self.clock.dt = datetime(2026, 12, 4, 14, 10, 0)
        t = self.make_tracker()
        for _ in range(120):
            self.clock.advance(1.0)
            self.idle_sec = 0.0
            t.tick()
        t.save()

        hours = dict((h, sec) for h, sec, _ in t.today_hourly_breakdown())
        self.assertIn(8, hours)
        self.assertIn(18, hours)
        self.assertEqual(hours[14], 120)

        # Reload from disk and verify hourly_seconds persisted
        t2 = self.make_tracker()
        hours2 = dict((h, sec) for h, sec, _ in t2.today_hourly_breakdown())
        self.assertEqual(hours2[14], 120)

    def test_ui_pill_card_and_screen_clamp_compatibility(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "windows")
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtWidgets import QApplication
        from ui import BASE_DRAWER_H, BASE_SHADOW_PAD, DeskFocusWindow

        app = QApplication.instance() or QApplication([])
        data = self.storage.load()
        data.anchor_right = 99999
        data.anchor_bottom = 99999
        self.storage.save(data)

        t = self.make_tracker()
        win = DeskFocusWindow(t, Path(__file__).resolve().with_name("app.pyw"))
        win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        avail = app.primaryScreen().availableGeometry()

        # Verify minimal tray menu: strictly ONLY Autostart + Quit
        tray_labels = [a.text() for a in win.tray.contextMenu().actions() if not a.isSeparator()]
        self.assertEqual(tray_labels, ["开机自启", "退出"])

        # Verify card clamps cleanly inside primary screen despite bogus saved monitor coords
        self.assertGreaterEqual(win.x(), avail.left() - 20)
        self.assertLessEqual(win.x() + win.width(), avail.right() + 20)
        self.assertLessEqual(win.y() + win.height(), avail.bottom() + 20)

        # Dual button mode switching (rest <-> work)
        win._on_rest_clicked()
        self.assertEqual(t.state, WorkState.RESTING)
        win._on_work_clicked()
        self.assertEqual(t.state, WorkState.WORKING)

        # Opacity persistence
        win._apply_opacity(0.60, save=True)
        self.assertAlmostEqual(self.storage.load().opacity, 0.60, places=2)
        win._apply_opacity(0.78, save=True)

        # Scaling support + persistence + 8-direction edge/corner hit detection
        w_default = win.width()
        win._apply_scale(1.2, save=True)
        self.assertGreater(win.width(), w_default)
        self.assertAlmostEqual(self.storage.load().scale, 1.2, places=2)
        win._apply_scale(1.0, save=True)

        pad = BASE_SHADOW_PAD
        w, h = win.width(), win.height()
        self.assertEqual(win._detect_resize_edge(QPointF(pad + 2, h / 2)), "l")
        self.assertEqual(win._detect_resize_edge(QPointF(w - pad - 2, h / 2)), "r")
        self.assertEqual(win._detect_resize_edge(QPointF(w / 2, pad + 2)), "t")
        self.assertEqual(win._detect_resize_edge(QPointF(w / 2, h - pad - 2)), "b")
        self.assertEqual(win._detect_resize_edge(QPointF(pad + 3, pad + 3)), "tl")
        self.assertEqual(win._detect_resize_edge(QPointF(w - pad - 3, pad + 3)), "tr")
        self.assertEqual(win._detect_resize_edge(QPointF(pad + 3, h - pad - 3)), "bl")
        self.assertEqual(win._detect_resize_edge(QPointF(w - pad - 3, h - pad - 3)), "br")
        self.assertEqual(win._detect_resize_edge(QPointF(w / 2, h / 2)), "")

        # Collapse to flat capsule pill and verify horizontal proportions
        win._apply_mode(True)
        self.assertGreater(win.width(), win.height() * 2)

        # Expand back to card and verify 2-tab Today/Week drawer switch & toggle
        win._apply_mode(False)
        compact_h = win.height()
        win._on_dock_segment_clicked("today")
        win._on_drawer_ratio_step(1.0)
        self.assertEqual(win.height(), compact_h + BASE_DRAWER_H)
        self.assertEqual(win.stats_drawer.view_mode, "today")

        win._on_dock_segment_clicked("week")
        self.assertEqual(win.stats_drawer.view_mode, "week")
        self.assertTrue(win._stats_open)

        win._on_dock_segment_clicked("week")
        self.assertFalse(win._stats_open)
        win._on_drawer_ratio_step(0.0)
        self.assertEqual(win.height(), compact_h)

        self.assertLessEqual(win.x() + win.width(), avail.right() + 20)
        self.assertLessEqual(win.y() + win.height(), avail.bottom() + 20)
        win.tray.hide()
        win.close()


if __name__ == "__main__":
    unittest.main()
