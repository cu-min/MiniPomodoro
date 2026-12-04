from __future__ import annotations

import ctypes
import sys
import time
from datetime import datetime
from enum import Enum
from typing import Callable

from storage import AppData, Storage, local_day_key, week_day_keys


class WorkState(str, Enum):
    WORKING = "working"
    AWAY = "away"
    RESTING = "resting"


if sys.platform == "win32":
    from ctypes import wintypes

    class _LASTINPUTINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("dwTime", wintypes.DWORD),
        ]


def elapsed_tick_seconds(now_tick: int, last_input_tick: int) -> float:
    """Compute elapsed seconds handling 32-bit GetTickCount wraparound (~49.7 days)."""
    elapsed_ms = (int(now_tick) - int(last_input_tick)) & 0xFFFFFFFF
    return elapsed_ms / 1000.0


def get_windows_idle_seconds() -> float:
    """Return seconds elapsed since the last global mouse or keyboard input."""
    if sys.platform != "win32":
        return 0.0
    try:
        info = _LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(_LASTINPUTINFO)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        now_tick = ctypes.windll.kernel32.GetTickCount()
        return elapsed_tick_seconds(now_tick, info.dwTime)
    except (OSError, AttributeError):
        return 0.0


class FocusTracker:
    """Tracks active computer work time using global idle detection and silent breaks."""

    def __init__(
        self,
        storage: Storage | None = None,
        idle_provider: Callable[[], float] | None = None,
        now_provider: Callable[[], float] | None = None,
        date_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self.storage = storage or Storage()
        self.data: AppData = self.storage.load()
        self._get_idle = idle_provider or get_windows_idle_seconds
        self._now = now_provider or time.monotonic
        self._date = date_provider or datetime.now

        self.current_day: str = local_day_key(self._date().date())
        self.state: WorkState = WorkState.WORKING
        self.session_seconds: float = 0.0
        self.pending_seconds: float = 0.0
        self.break_end_mono: float = 0.0
        self.break_total_seconds: int = self.data.break_minutes * 60
        self.break_remaining_seconds: int = 0
        self.status_notice: str = ""
        self._notice_until_mono: float = 0.0

        self._last_tick_mono: float = self._now()
        self._last_save_mono: float = self._last_tick_mono
        self._unsaved_acc: float = 0.0
        self._frac_acc: float = 0.0

        # Evaluate initial idle state immediately on startup.
        initial_idle = self._get_idle()
        if initial_idle >= self.idle_threshold_seconds:
            self.state = WorkState.AWAY

    @property
    def idle_threshold_seconds(self) -> float:
        return float(self.data.idle_minutes * 60)

    @property
    def grace_seconds(self) -> float:
        # Active within 45s counts live; 45s..threshold sits in tentative buffer
        # and only commits if input resumes before threshold.
        return min(45.0, self.idle_threshold_seconds * 0.4)

    @property
    def today_seconds(self) -> int:
        return self.data.daily_seconds.get(self.current_day, 0)

    @property
    def week_seconds(self) -> int:
        return sum(self.data.daily_seconds.get(k, 0) for k in week_day_keys(self._date().date()))

    def week_breakdown(self) -> list[tuple[str, int, bool]]:
        today_dt = self._date().date()
        keys = week_day_keys(today_dt)
        labels = ["一", "二", "三", "四", "五", "六", "日"]
        return [
            (labels[i], self.data.daily_seconds.get(keys[i], 0), keys[i] == self.current_day)
            for i in range(7)
        ]

    def today_hourly_breakdown(self) -> list[tuple[int, int, bool]]:
        """Return [(hour, seconds, is_current_hour), ...] covering 8..18 and any active hours outside it."""
        now_dt = self._date()
        current_hour = now_dt.hour
        hour_map = self.data.hourly_seconds.get(self.current_day, {})
        active_hours = [int(h) for h, sec in hour_map.items() if sec > 0]

        start_h = min([8] + active_hours)
        end_h = max([18] + active_hours)
        # Keep the current hour visible if user is actively working outside 8..18.
        if self.state == WorkState.WORKING:
            start_h = min(start_h, current_hour)
            end_h = max(end_h, current_hour)
        # Cap span gracefully to keep bars crisp when active across very wide hours.
        if end_h - start_h > 15:
            start_h = max(0, end_h - 15)

        return [
            (h, hour_map.get(str(h), 0), h == current_hour)
            for h in range(start_h, end_h + 1)
        ]

    def set_thresholds(self, idle_minutes: int, break_minutes: int) -> None:
        self.data.idle_minutes = max(1, min(120, int(idle_minutes)))
        self.data.break_minutes = max(1, min(120, int(break_minutes)))
        if self.state != WorkState.RESTING:
            self.break_total_seconds = self.data.break_minutes * 60
        self.save()

    def start_break(self) -> None:
        self._commit_pending()
        self.break_total_seconds = self.data.break_minutes * 60
        self.break_remaining_seconds = self.break_total_seconds
        self.break_end_mono = self._now() + self.break_total_seconds
        self.state = WorkState.RESTING
        self.session_seconds = 0.0
        self.status_notice = ""
        self.save()

    def stop_break(self, completed: bool = False) -> None:
        if self.state != WorkState.RESTING:
            return
        self.break_remaining_seconds = 0
        self.break_end_mono = 0.0
        idle_sec = self._get_idle()
        self.state = WorkState.AWAY if idle_sec >= self.idle_threshold_seconds else WorkState.WORKING
        self.session_seconds = 0.0
        if completed:
            self.status_notice = "休息结束，已恢复自动计时"
            self._notice_until_mono = self._now() + 4.0
        self.save()

    def resume_work(self) -> None:
        """Immediately switch back to active working state from resting or away."""
        if self.state == WorkState.RESTING:
            self.break_remaining_seconds = 0
            self.break_end_mono = 0.0
        self.state = WorkState.WORKING
        self.pending_seconds = 0.0
        self.status_notice = ""
        self.save()

    def save(self) -> None:
        self.storage.save(self.data)
        self._last_save_mono = self._now()
        self._unsaved_acc = 0.0

    def _add_work_seconds(self, sec: float) -> None:
        if sec <= 0:
            return
        self._frac_acc += sec
        whole = int(self._frac_acc)
        if whole > 0:
            self._frac_acc -= whole
            self.data.daily_seconds[self.current_day] = (
                self.data.daily_seconds.get(self.current_day, 0) + whole
            )
            hour_key = str(self._date().hour)
            day_hours = self.data.hourly_seconds.setdefault(self.current_day, {})
            day_hours[hour_key] = min(3600, day_hours.get(hour_key, 0) + whole)
            self._unsaved_acc += whole
        self.session_seconds += sec

    def _commit_pending(self) -> None:
        if self.pending_seconds > 0:
            self._add_work_seconds(self.pending_seconds)
            self.pending_seconds = 0.0

    def tick(self) -> None:
        now = self._now()
        delta = max(0.0, now - self._last_tick_mono)
        self._last_tick_mono = now

        if self.status_notice and now >= self._notice_until_mono:
            self.status_notice = ""

        # Handle local midnight rollover cleanly without attributing sleep or cross-day spikes.
        today_key = local_day_key(self._date().date())
        if today_key != self.current_day:
            self.pending_seconds = 0.0
            self._frac_acc = 0.0
            self.session_seconds = 0.0
            self.current_day = today_key
            self.save()

        # If the PC slept/hibernated (large jump between 1s ticks), skip sleep duration.
        if delta > 10.0:
            self.pending_seconds = 0.0
            if self.state == WorkState.RESTING:
                rem = max(0.0, self.break_end_mono - now)
                if rem <= 0:
                    self.stop_break(completed=True)
                else:
                    self.break_remaining_seconds = int(rem + 0.999)
                return
            idle_sec = self._get_idle()
            if idle_sec >= self.idle_threshold_seconds:
                self.state = WorkState.AWAY
                self.session_seconds = 0.0
            else:
                self.state = WorkState.WORKING
            return

        if self.state == WorkState.RESTING:
            rem = self.break_end_mono - now
            if rem <= 0:
                self.stop_break(completed=True)
            else:
                self.break_remaining_seconds = int(rem + 0.999)
            return

        idle_sec = self._get_idle()
        threshold = self.idle_threshold_seconds

        if idle_sec >= threshold:
            # User has been idle for >= threshold: discard unconfirmed tentative tail.
            if self.state != WorkState.AWAY:
                self.state = WorkState.AWAY
                self.pending_seconds = 0.0
                self.session_seconds = 0.0
                self.save()
            return

        # User is not away (< threshold).
        if self.state == WorkState.AWAY:
            self.state = WorkState.WORKING
            self.pending_seconds = 0.0
            self.session_seconds = 0.0

        if idle_sec < self.grace_seconds:
            # Active input recently: commit any reading pause plus this tick.
            self._commit_pending()
            self._add_work_seconds(delta)
        else:
            # Short pause (between grace and threshold): buffer until input resumes or away.
            self.pending_seconds += delta

        if self._unsaved_acc >= 15 or (now - self._last_save_mono >= 30.0 and self._unsaved_acc > 0):
            self.save()
