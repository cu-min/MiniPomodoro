from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict


DEFAULT_IDLE_MINUTES = 5
DEFAULT_BREAK_MINUTES = 10
DEFAULT_SCALE = 1.0
MIN_SCALE = 0.75
MAX_SCALE = 1.50
DEFAULT_OPACITY = 0.84
MIN_OPACITY = 0.45
MAX_OPACITY = 1.00


def local_day_key(d: date | None = None) -> str:
    target = d or datetime.now().date()
    return target.strftime("%Y-%m-%d")


def week_day_keys(reference: date | None = None) -> list[str]:
    today = reference or datetime.now().date()
    monday = today - timedelta(days=today.weekday())
    return [local_day_key(monday + timedelta(days=i)) for i in range(7)]


@dataclass
class AppData:
    daily_seconds: Dict[str, int] = field(default_factory=dict)
    hourly_seconds: Dict[str, Dict[str, int]] = field(default_factory=dict)
    idle_minutes: int = DEFAULT_IDLE_MINUTES
    break_minutes: int = DEFAULT_BREAK_MINUTES
    anchor_right: int | None = None
    anchor_bottom: int | None = None
    collapsed: bool = False
    scale: float = DEFAULT_SCALE
    opacity: float = DEFAULT_OPACITY


class Storage:
    """JSON persistence for daily work seconds, thresholds, and docked anchor."""

    def __init__(self, file_path: Path | None = None) -> None:
        self.file_path = file_path or (Path(__file__).resolve().parent / "data.json")

    def load(self) -> AppData:
        data = AppData()
        if not self.file_path.exists():
            return data
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
        except Exception:
            return data

        if not isinstance(raw, dict):
            return data

        daily = raw.get("daily_seconds")
        if isinstance(daily, dict):
            for k, v in daily.items():
                if isinstance(k, str) and isinstance(v, (int, float)) and v >= 0:
                    data.daily_seconds[k] = int(v)

        hourly = raw.get("hourly_seconds")
        if isinstance(hourly, dict):
            for day_k, hour_map in hourly.items():
                if isinstance(day_k, str) and isinstance(hour_map, dict):
                    clean_hours: Dict[str, int] = {}
                    for hk, hv in hour_map.items():
                        if isinstance(hk, str) and hk.isdigit() and 0 <= int(hk) <= 23 and isinstance(hv, (int, float)) and hv >= 0:
                            clean_hours[str(int(hk))] = min(3600, int(hv))
                    if clean_hours:
                        data.hourly_seconds[day_k] = clean_hours

        idle_m = raw.get("idle_minutes")
        if isinstance(idle_m, (int, float)) and 1 <= idle_m <= 120:
            data.idle_minutes = int(round(idle_m))

        break_m = raw.get("break_minutes")
        if isinstance(break_m, (int, float)) and 1 <= break_m <= 120:
            data.break_minutes = int(round(break_m))

        ar = raw.get("anchor_right")
        ab = raw.get("anchor_bottom")
        if isinstance(ar, int) and isinstance(ab, int):
            data.anchor_right = ar
            data.anchor_bottom = ab

        collapsed = raw.get("collapsed")
        if isinstance(collapsed, bool):
            data.collapsed = collapsed

        scale = raw.get("scale")
        if isinstance(scale, (int, float)) and MIN_SCALE <= scale <= MAX_SCALE:
            data.scale = round(float(scale), 2)

        opacity = raw.get("opacity")
        if isinstance(opacity, (int, float)) and MIN_OPACITY <= opacity <= MAX_OPACITY:
            data.opacity = round(float(opacity), 2)

        return data

    def save(self, data: AppData) -> None:
        payload = {
            "daily_seconds": data.daily_seconds,
            "hourly_seconds": data.hourly_seconds,
            "idle_minutes": data.idle_minutes,
            "break_minutes": data.break_minutes,
            "anchor_right": data.anchor_right,
            "anchor_bottom": data.anchor_bottom,
            "collapsed": data.collapsed,
            "scale": round(float(data.scale), 2),
            "opacity": round(float(data.opacity), 2),
        }
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.file_path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp_path.replace(self.file_path)
