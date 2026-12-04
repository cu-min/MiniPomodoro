from __future__ import annotations

import math
import sys
import winreg
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSlider,
    QSpinBox,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from storage import MAX_OPACITY, MAX_SCALE, MIN_OPACITY, MIN_SCALE
from tracker import FocusTracker, WorkState


BASE_SHADOW_PAD = 14
BASE_CARD_W = 328
BASE_CARD_H = 374
BASE_DRAWER_H = 158
BASE_TUNE_H = 104

BASE_PILL_PAD = 10
BASE_PILL_W = 158
BASE_PILL_H = 36

SCREEN_MARGIN = 18
AUTOSTART_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_APP_NAME = "MiniPomodoroDesk"


def make_font(
    family: str,
    pixel_size: int,
    weight: QFont.Weight = QFont.Weight.Normal,
    bold: bool = False,
) -> QFont:
    f = QFont(family)
    f.setPixelSize(max(9, int(round(pixel_size))))
    # Microsoft YaHei UI on Windows only ships Regular (400) and Bold (700);
    # promote DemiBold -> Bold so Chinese labels render crisply instead of falling back to thin 400.
    if bold or weight >= QFont.Weight.DemiBold:
        f.setBold(True)
    elif weight != QFont.Weight.Normal:
        f.setWeight(weight)
    f.setStyleHint(QFont.StyleHint.SansSerif)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return f


def draw_crisp_text(p: QPainter, rect: QRectF, flags: Qt.AlignmentFlag, text: str, color: QColor) -> None:
    """Paint high-legibility text with a subtle 1px shadow so translucent glass never blurs glyphs."""
    p.setPen(QColor(0, 0, 0, 125))
    p.drawText(rect.translated(0.0, 1.0), flags, text)
    p.setPen(color)
    p.drawText(rect, flags, text)


def format_hms(total_seconds: int) -> str:
    total_seconds = max(0, int(total_seconds))
    h, rem = divmod(total_seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def format_ms(total_seconds: int) -> str:
    total_seconds = max(0, int(total_seconds))
    m, s = divmod(total_seconds, 60)
    return f"{m:02d}:{s:02d}"


def format_compact_work(total_seconds: int) -> str:
    minutes = max(0, int(total_seconds) // 60)
    if minutes >= 60:
        h, m = divmod(minutes, 60)
        return f"{h}h{m:02d}"
    return f"{minutes}m"


def format_human_duration(total_seconds: int) -> str:
    minutes = max(0, int(total_seconds) // 60)
    if minutes >= 60:
        h, m = divmod(minutes, 60)
        return f"{h}h {m:02d}m"
    return f"{minutes} 分钟"


def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, AUTOSTART_APP_NAME)
            return True
    except OSError:
        return False


def set_autostart_enabled(enabled: bool, script_path: Path) -> bool:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            AUTOSTART_REG_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                current_exe = Path(sys.executable)
                pythonw = current_exe.with_name("pythonw.exe")
                exe = str(pythonw if pythonw.exists() else current_exe)
                cmd = f'"{exe}" "{script_path}"'
                winreg.SetValueEx(key, AUTOSTART_APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, AUTOSTART_APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def draw_diagonal_arrows(p: QPainter, cx: float, cy: float, size: float, outward: bool, color: QColor, shift: float = 0.0) -> None:
    """Draw unmistakable shafted diagonal resize arrows (outward = expand, inward = collapse)."""
    pen = QPen(color, max(1.3, size * 0.125), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    half = size * 0.42
    head = size * 0.28

    if outward:
        # Top-right arrow pointing UP-RIGHT + Bottom-left arrow pointing DOWN-LEFT
        s = shift
        # Upper-right tip
        tx1, ty1 = cx + half + s, cy - half - s
        p.drawLine(QPointF(cx + 1.2, cy - 1.2), QPointF(tx1, ty1))
        p.drawLine(QPointF(tx1, ty1), QPointF(tx1 - head, ty1))
        p.drawLine(QPointF(tx1, ty1), QPointF(tx1, ty1 + head))
        # Lower-left tip
        tx2, ty2 = cx - half - s, cy + half + s
        p.drawLine(QPointF(cx - 1.2, cy + 1.2), QPointF(tx2, ty2))
        p.drawLine(QPointF(tx2, ty2), QPointF(tx2 + head, ty2))
        p.drawLine(QPointF(tx2, ty2), QPointF(tx2, ty2 - head))
    else:
        # Inward arrows pointing toward center from top-right & bottom-left
        s = shift
        # Upper-right pointing down-left toward (cx + 1.4, cy - 1.4)
        ix1, iy1 = cx + 1.4 - s * 0.4, cy - 1.4 + s * 0.4
        ox1, oy1 = cx + half + 0.8, cy - half - 0.8
        p.drawLine(QPointF(ox1, oy1), QPointF(ix1, iy1))
        p.drawLine(QPointF(ix1, iy1), QPointF(ix1 + head, iy1))
        p.drawLine(QPointF(ix1, iy1), QPointF(ix1, iy1 - head))
        # Lower-left pointing up-right toward (cx - 1.4, cy + 1.4)
        ix2, iy2 = cx - 1.4 + s * 0.4, cy + 1.4 - s * 0.4
        ox2, oy2 = cx - half - 0.8, cy + half + 0.8
        p.drawLine(QPointF(ox2, oy2), QPointF(ix2, iy2))
        p.drawLine(QPointF(ix2, iy2), QPointF(ix2 - head, iy2))
        p.drawLine(QPointF(ix2, iy2), QPointF(ix2, iy2 + head))


def create_tray_icon() -> QIcon:
    """Crisp multi-resolution dark rounded-square minimalist clock icon for Windows 11 tray."""
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64):
        pix = QPixmap(sz, sz)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        m = sz * 0.08
        box = QRectF(m, m, sz - 2 * m, sz - 2 * m)
        r = sz * 0.27

        bg = QLinearGradient(box.topLeft(), box.bottomRight())
        bg.setColorAt(0.0, QColor("#18253d"))
        bg.setColorAt(1.0, QColor("#0c1322"))
        p.setBrush(bg)
        p.setPen(QPen(QColor("#38bdf8"), max(1.0, sz * 0.05)))
        p.drawRoundedRect(box, r, r)

        # Clean inner clock arc + crisp clock hands
        ring_m = sz * 0.24
        ring_rect = QRectF(ring_m, ring_m, sz - 2 * ring_m, sz - 2 * ring_m)
        grad = QLinearGradient(ring_rect.topLeft(), ring_rect.bottomRight())
        grad.setColorAt(0.0, QColor("#7dd3fc"))
        grad.setColorAt(1.0, QColor("#818cf8"))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(grad, max(1.4, sz * 0.095), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(ring_rect, 90 * 16, -260 * 16)

        cx = sz / 2.0
        cy = sz / 2.0
        hand_pen = QPen(QColor("#f8fafc"), max(1.2, sz * 0.08), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(hand_pen)
        p.drawLine(QPointF(cx, cy), QPointF(cx, cy - sz * 0.15))
        p.drawLine(QPointF(cx, cy), QPointF(cx + sz * 0.12, cy + sz * 0.05))
        p.end()
        icon.addPixmap(pix)
    return icon


class IconActionButton(QWidget):
    """Tactile top-bar icon button with hover glow, press scale, and crisp vector glyph."""

    clicked = Signal()

    def __init__(self, kind: str, tooltip: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.kind = kind
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._hovered = False
        self._pressed = False
        self._active = False
        self._scale = 1.0
        self.set_scale(1.0)

    def set_scale(self, s: float) -> None:
        self._scale = s
        sz = max(24, int(round(28 * s)))
        self.setFixedSize(sz, sz)
        self.update()

    def set_active(self, active: bool) -> None:
        self._active = active
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._pressed:
            self._pressed = False
            self.update()
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        inset = 1.6 if self._pressed else 0.8
        rect = QRectF(inset, inset, self.width() - inset * 2, self.height() - inset * 2)
        rad = 8.5 * self._scale

        if self._active:
            bg = QColor(56, 189, 248, 52)
            bd = QColor(56, 189, 248, 170)
            fg = QColor("#e0f2fe")
        elif self._hovered:
            bg = QColor(255, 255, 255, 32)
            bd = QColor(56, 189, 248, 145)
            fg = QColor("#ffffff")
        else:
            bg = QColor(255, 255, 255, 13)
            bd = QColor(255, 255, 255, 24)
            fg = QColor("#a5b4cc")

        p.setBrush(bg)
        p.setPen(QPen(bd, 1.0))
        p.drawRoundedRect(rect, rad, rad)

        cx = rect.center().x()
        cy = rect.center().y()
        if self.kind == "collapse":
            draw_diagonal_arrows(p, cx, cy, 13.0 * self._scale, outward=False, color=fg, shift=1.0 if self._hovered else 0.0)
        else:
            # Clean sliders icon
            s = self._scale
            pen = QPen(fg, max(1.3, 1.55 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(cx - 5.5 * s, cy - 3.0 * s), QPointF(cx + 5.5 * s, cy - 3.0 * s))
            p.drawLine(QPointF(cx - 5.5 * s, cy + 3.0 * s), QPointF(cx + 5.5 * s, cy + 3.0 * s))
            p.setBrush(QColor("#11192a"))
            p.drawEllipse(QPointF(cx + 2.0 * s, cy - 3.0 * s), 2.1 * s, 2.1 * s)
            p.drawEllipse(QPointF(cx - 2.0 * s, cy + 3.0 * s), 2.1 * s, 2.1 * s)


class StatusBadgeWidget(QWidget):
    """High-contrast status pill with animated breathing pulse ring."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = WorkState.WORKING
        self.phase = 0.0
        self._scale = 1.0
        self.set_scale(1.0)

    def set_scale(self, s: float) -> None:
        self._scale = s
        self.setFixedSize(int(round(88 * s)), int(round(28 * s)))
        self.update()

    def set_state(self, state: WorkState, phase: float) -> None:
        self.state = state
        self.phase = phase
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._scale

        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        radius = rect.height() / 2.0

        if self.state == WorkState.RESTING:
            bg = QColor(16, 185, 129, 62)
            border = QColor(52, 211, 153, 200)
            dot_c = QColor("#34d399")
            text_c = QColor("#ecfdf5")
            label = "休息中"
        elif self.state == WorkState.WORKING:
            bg = QColor(56, 189, 248, 64)
            border = QColor(56, 189, 248, 215)
            dot_c = QColor("#38bdf8")
            text_c = QColor("#ffffff")
            label = "工作中"
        else:
            bg = QColor(100, 116, 139, 44)
            border = QColor(148, 163, 184, 120)
            dot_c = QColor("#94a3b8")
            text_c = QColor("#cbd5e1")
            label = "已离开"

        p.setBrush(bg)
        p.setPen(QPen(border, 1.15))
        p.drawRoundedRect(rect, radius, radius)

        dot_cx = 15.5 * s
        dot_cy = rect.center().y()
        if self.state != WorkState.AWAY:
            pulse = self.phase % 1.0
            ripple_r = (3.4 + pulse * 5.8) * s
            ripple_c = QColor(dot_c)
            ripple_c.setAlpha(int(max(0.0, (1.0 - pulse) * 155)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ripple_c)
            p.drawEllipse(QPointF(dot_cx, dot_cy), ripple_r, ripple_r)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dot_c)
        p.drawEllipse(QPointF(dot_cx, dot_cy), 3.6 * s, 3.6 * s)

        p.setFont(make_font("Microsoft YaHei UI", int(round(12 * s)), bold=True))
        draw_crisp_text(
            p,
            QRectF(25 * s, 0, self.width() - 30 * s, self.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            label,
            text_c,
        )


class HeroRingWidget(QWidget):
    """Luminous breathing progress ring with orbiting glow tip and smooth digit tick."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = WorkState.WORKING
        self.progress = 1.0
        self.main_text = "00:00:00"
        self.sub_text = "今日累计"
        self.phase = 0.0
        self._tick_slide = 1.0
        self._scale = 1.0
        self.set_scale(1.0)

        self._digit_anim = QVariantAnimation(self)
        self._digit_anim.setDuration(190)
        self._digit_anim.setStartValue(0.0)
        self._digit_anim.setEndValue(1.0)
        self._digit_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._digit_anim.valueChanged.connect(self._on_digit_slide)

    def set_scale(self, s: float) -> None:
        self._scale = s
        sz = int(round(192 * s))
        self.setFixedSize(sz, sz)
        self.update()

    def _on_digit_slide(self, val) -> None:
        self._tick_slide = float(val)
        self.update()

    def set_display(self, state: WorkState, progress: float, main_text: str, sub_text: str, phase: float) -> None:
        text_changed = main_text != self.main_text
        self.state = state
        self.progress = max(0.0, min(1.0, progress))
        self.main_text = main_text
        self.sub_text = sub_text
        self.phase = phase
        if text_changed:
            self._digit_anim.stop()
            self._digit_anim.start()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._scale

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        radius = 79.0 * s
        ring_rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        breath = 0.86 + 0.14 * math.sin(self.phase * math.tau * 0.65) if self.state != WorkState.AWAY else 0.5

        if self.state == WorkState.RESTING:
            c1, c2 = QColor("#10b981"), QColor("#5eead4")
            halo_c = QColor(16, 185, 129, int(44 * breath))
        elif self.state == WorkState.WORKING:
            c1, c2 = QColor("#38bdf8"), QColor("#818cf8")
            halo_c = QColor(56, 189, 248, int(46 * breath))
        else:
            c1, c2 = QColor("#475569"), QColor("#64748b")
            halo_c = QColor(100, 116, 139, 16)

        halo = QRadialGradient(cx, cy, radius + 18 * s)
        halo.setColorAt(0.62, QColor(0, 0, 0, 0))
        halo.setColorAt(0.84, halo_c)
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(halo)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), radius + 18 * s, radius + 18 * s)

        disc_grad = QRadialGradient(cx, cy - 24 * s, radius)
        disc_grad.setColorAt(0.0, QColor(255, 255, 255, 12))
        disc_grad.setColorAt(1.0, QColor(6, 10, 20, 52))
        p.setBrush(disc_grad)
        p.drawEllipse(QPointF(cx, cy), radius - 4 * s, radius - 4 * s)

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 22), 6.2 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(ring_rect)

        if self.progress > 0.002:
            grad = QLinearGradient(ring_rect.topLeft(), ring_rect.bottomRight())
            grad.setColorAt(0.0, c1)
            grad.setColorAt(1.0, c2)

            glow_col = QColor(c1)
            glow_col.setAlpha(int((80 if self.state != WorkState.AWAY else 24) * breath))
            p.setPen(QPen(glow_col, 12.0 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            span_angle = int(round(-360.0 * self.progress * 16))
            p.drawArc(ring_rect, 90 * 16, span_angle)

            p.setPen(QPen(grad, 6.2 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(ring_rect, 90 * 16, span_angle)

            if self.state != WorkState.AWAY:
                theta = -math.pi / 2.0 + math.tau * self.progress
                tip_x = cx + radius * math.cos(theta)
                tip_y = cy + radius * math.sin(theta)
                tip_glow = QRadialGradient(tip_x, tip_y, 8.8 * s)
                tip_glow.setColorAt(0.0, QColor(255, 255, 255, int(235 * breath)))
                tip_glow.setColorAt(0.45, QColor(c1.red(), c1.green(), c1.blue(), int(170 * breath)))
                tip_glow.setColorAt(1.0, QColor(0, 0, 0, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(tip_glow)
                p.drawEllipse(QPointF(tip_x, tip_y), 8.8 * s, 8.8 * s)

        offset_y = (1.0 - self._tick_slide) * 2.2 * s
        font_px = int(round((29 if len(self.main_text) > 5 else 36) * s))
        p.setFont(make_font("Segoe UI", font_px, bold=True))
        main_color = QColor("#ffffff") if self.state != WorkState.AWAY else QColor("#e2e8f0")
        main_color.setAlpha(int(225 + 30 * self._tick_slide))
        draw_crisp_text(p, QRectF(16 * s, cy - 26 * s + offset_y, self.width() - 32 * s, 38 * s), Qt.AlignmentFlag.AlignCenter, self.main_text, main_color)

        p.setFont(make_font("Microsoft YaHei UI", int(round(11 * s)), bold=True))
        draw_crisp_text(p, QRectF(18 * s, cy + 16 * s, self.width() - 36 * s, 20 * s), Qt.AlignmentFlag.AlignCenter, self.sub_text, QColor("#cbd5e1"))


class TactileActionButton(QWidget):
    """Tactile glass pill button with hover glow, press bounce, and click ripple flare."""

    clicked = Signal()

    def __init__(self, label: str, accent_start: str, accent_end: str, dark_text: str, icon_kind: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.label = label
        self.accent_start = QColor(accent_start)
        self.accent_end = QColor(accent_end)
        self.dark_text = QColor(dark_text)
        self.icon_kind = icon_kind
        self.active = False
        self._hovered = False
        self._pressed = False
        self._ripple = 0.0
        self._ripple_pos = QPointF(0, 0)
        self._scale = 1.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_scale(1.0)

        self._ripple_anim = QVariantAnimation(self)
        self._ripple_anim.setDuration(320)
        self._ripple_anim.setStartValue(0.0)
        self._ripple_anim.setEndValue(1.0)
        self._ripple_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ripple_anim.valueChanged.connect(self._on_ripple)

    def set_scale(self, s: float) -> None:
        self._scale = s
        self.setFixedHeight(int(round(36 * s)))
        self.update()

    def _on_ripple(self, val) -> None:
        self._ripple = float(val)
        self.update()

    def set_state(self, active: bool, label: str | None = None) -> None:
        self.active = active
        if label is not None:
            self.label = label
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self._ripple_pos = event.position()
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._pressed:
            self._pressed = False
            if self.rect().contains(event.position().toPoint()):
                self._ripple_anim.stop()
                self._ripple_anim.start()
                self.clicked.emit()
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._scale

        inset = (1.8 if self._pressed else (0.5 if self._hovered else 1.0)) * s
        rect = QRectF(inset, inset, self.width() - inset * 2, self.height() - inset * 2)
        radius = rect.height() / 2.0

        clip = QPainterPath()
        clip.addRoundedRect(rect, radius, radius)

        if self.active:
            grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
            grad.setColorAt(0.0, self.accent_start.lighter(112 if self._hovered else 100))
            grad.setColorAt(1.0, self.accent_end.lighter(110 if self._hovered else 100))
            p.fillPath(clip, grad)
            border_c = QColor(255, 255, 255, 110 if self._hovered else 70)
            fg = self.dark_text
        else:
            bg_alpha = 40 if self._hovered else 24
            p.fillPath(clip, QColor(255, 255, 255, bg_alpha))
            border_c = QColor(self.accent_start.red(), self.accent_start.green(), self.accent_start.blue(), 190 if self._hovered else 78)
            fg = QColor("#ffffff") if self._hovered else QColor("#f1f5f9")

        # Click ripple flare
        if 0.0 < self._ripple < 1.0:
            p.save()
            p.setClipPath(clip)
            r = self._ripple * rect.width() * 0.9
            rc = QColor(255, 255, 255, int((1.0 - self._ripple) * 115))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(rc)
            p.drawEllipse(self._ripple_pos, r, r)
            p.restore()

        # Subtle top glass shine
        p.save()
        p.setClipPath(clip)
        shine = QLinearGradient(0, rect.top(), 0, rect.center().y())
        shine.setColorAt(0.0, QColor(255, 255, 255, 50 if self.active else 22))
        shine.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(shine)
        p.drawRect(QRectF(rect.left(), rect.top(), rect.width(), rect.height() * 0.5))
        p.restore()

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(border_c, 1.1))
        p.drawRoundedRect(rect, radius, radius)

        # Mini icon + label centered cleanly
        font = make_font("Microsoft YaHei UI", int(round(12 * s)), QFont.Weight.Bold if self.active else QFont.Weight.DemiBold)
        p.setFont(font)
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(self.label)
        icon_w = 10 * s
        gap = 5 * s
        start_x = rect.center().x() - (icon_w + gap + tw) / 2.0
        cy = rect.center().y()

        if self.icon_kind == "work":
            # Crisp focus dot-in-ring icon
            p.setPen(QPen(fg if self.active else self.accent_start, 1.4 * s))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(start_x + 4.5 * s, cy), 4.2 * s, 4.2 * s)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fg if self.active else self.accent_start)
            p.drawEllipse(QPointF(start_x + 4.5 * s, cy), 1.8 * s, 1.8 * s)
        else:
            # Crisp rest crescent / break icon
            p.setPen(QPen(fg if self.active else self.accent_start, 1.5 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(start_x, cy - 4.5 * s, 9 * s, 9 * s), 45 * 16, 225 * 16)

        if self.active:
            p.setPen(fg)
            p.drawText(QRectF(start_x + icon_w + gap, rect.top(), tw + 4, rect.height()), Qt.AlignmentFlag.AlignVCenter, self.label)
        else:
            draw_crisp_text(p, QRectF(start_x + icon_w + gap, rect.top(), tw + 4, rect.height()), Qt.AlignmentFlag.AlignVCenter, self.label, fg)


class StatsDockBar(QWidget):
    """Bottom 2-tab interactive dock: Today (hourly chart) & Week (7-day chart)."""

    segment_clicked = Signal(str)  # "today" | "week"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.today_text = "0m"
        self.week_text = "0.0h"
        self.chevron_angle = 0.0
        self.drawer_open = False
        self.active_focus = "today"
        self._hover_seg = ""
        self._press_seg = ""
        self._seg_rects: dict[str, QRectF] = {}
        self._scale = 1.0
        self.set_scale(1.0)

    def set_scale(self, s: float) -> None:
        self._scale = s
        self.setFixedHeight(int(round(42 * s)))
        self.update()

    def set_summary(self, today_text: str, week_text: str) -> None:
        self.today_text = today_text
        self.week_text = week_text
        self.update()

    def set_drawer_state(self, angle: float, drawer_open: bool, active_focus: str) -> None:
        self.chevron_angle = angle
        self.drawer_open = drawer_open
        self.active_focus = active_focus
        self.update()

    def _hit_segment(self, pos: QPointF) -> str:
        for name, rect in self._seg_rects.items():
            if rect.contains(pos):
                return name
        return ""

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        seg = self._hit_segment(event.position())
        if seg != self._hover_seg:
            self._hover_seg = seg
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_seg = ""
        self._press_seg = ""
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_seg = self._hit_segment(event.position())
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._press_seg:
            seg = self._hit_segment(event.position())
            pressed = self._press_seg
            self._press_seg = ""
            self.update()
            if seg and seg == pressed:
                self.segment_clicked.emit(seg)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._scale
        w = float(self.width())
        h = float(self.height())
        gap = 8.0 * s
        half_w = (w - gap) / 2.0

        r_today = QRectF(0, 1, half_w, h - 2)
        r_week = QRectF(half_w + gap, 1, half_w, h - 2)
        self._seg_rects = {"today": r_today, "week": r_week}

        def draw_tab(name: str, rect: QRectF, title: str, value: str, accent: QColor) -> None:
            is_selected = self.drawer_open and self.active_focus == name
            hov = self._hover_seg == name
            prs = self._press_seg == name
            d = rect.adjusted(1.2, 1.2, -1.2, -1.2) if prs else rect

            if is_selected:
                bg = QColor(accent.red(), accent.green(), accent.blue(), 66 if hov else 50)
                bd = QColor(accent.red(), accent.green(), accent.blue(), 220 if hov else 185)
            elif hov:
                bg = QColor(255, 255, 255, 38)
                bd = QColor(accent.red(), accent.green(), accent.blue(), 175)
            else:
                bg = QColor(255, 255, 255, 22)
                bd = QColor(255, 255, 255, 42)

            p.setBrush(bg)
            p.setPen(QPen(bd, 1.15))
            p.drawRoundedRect(d, 12 * s, 12 * s)

            # High-contrast bold label (clearly visible at any opacity & light wallpaper)
            p.setFont(make_font("Microsoft YaHei UI", int(round(12 * s)), bold=True))
            draw_crisp_text(
                p,
                QRectF(d.left() + 11 * s, d.top(), 34 * s, d.height()),
                Qt.AlignmentFlag.AlignVCenter,
                title,
                QColor("#ffffff") if (is_selected or hov) else QColor("#f1f5f9"),
            )

            # Bright bold value readout
            p.setFont(make_font("Segoe UI", int(round(13 * s)), bold=True))
            val_col = QColor("#ffffff") if (is_selected or hov) else QColor("#bae6fd" if name == "today" else "#e0e7ff")
            draw_crisp_text(
                p,
                QRectF(d.left() + 42 * s, d.top(), d.width() - 66 * s, d.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                value,
                val_col,
            )

            # Animated chevron for this tab
            cx = d.right() - 14.0 * s
            cy = d.center().y()
            angle = self.chevron_angle if self.active_focus == name else 0.0
            p.save()
            p.translate(cx, cy)
            p.rotate(angle)
            chev_col = accent if (is_selected or hov) else QColor("#cbd5e1")
            p.setPen(QPen(chev_col, 1.65 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawLine(QPointF(-3.6 * s, -1.7 * s), QPointF(0.0, 2.0 * s))
            p.drawLine(QPointF(0.0, 2.0 * s), QPointF(3.6 * s, -1.7 * s))
            p.restore()

        draw_tab("today", r_today, "今日", self.today_text, QColor("#38bdf8"))
        draw_tab("week", r_week, "本周", self.week_text, QColor("#818cf8"))


class DailyStatsDrawerWidget(QWidget):
    """Expandable focus drawer switching cleanly between Today's hourly timeline & Week's 7-day bars."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.week_bars: list[tuple[str, int, bool]] = [("一", 0, False)] * 7
        self.hour_bars: list[tuple[int, int, bool]] = [(h, 0, False) for h in range(8, 19)]
        self.today_seconds: int = 0
        self.week_seconds: int = 0
        self.shimmer_phase: float = 0.0
        self.rise_progress: float = 1.0
        self.view_mode: str = "today"  # "today" | "week"
        self._bar_rects: list[QRectF] = []
        self._hover_idx: int = -1
        self._scale = 1.0
        self.set_scale(1.0)

        self._rise_anim = QVariantAnimation(self)
        self._rise_anim.setDuration(480)
        self._rise_anim.setStartValue(0.0)
        self._rise_anim.setEndValue(1.0)
        self._rise_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._rise_anim.valueChanged.connect(self._on_rise)

    def set_scale(self, s: float) -> None:
        self._scale = s
        self.setFixedHeight(int(round(BASE_DRAWER_H * s)))
        self.update()

    def _on_rise(self, val) -> None:
        self.rise_progress = float(val)
        self.update()

    def play_open_animation(self, view_mode: str = "today") -> None:
        self.view_mode = view_mode
        self._hover_idx = -1
        self._rise_anim.stop()
        self.rise_progress = 0.0
        self._rise_anim.start()

    def set_data(
        self,
        hour_bars: list[tuple[int, int, bool]],
        week_bars: list[tuple[str, int, bool]],
        today_sec: int,
        week_sec: int,
        shimmer: float,
    ) -> None:
        self.hour_bars = hour_bars
        self.week_bars = week_bars
        self.today_seconds = today_sec
        self.week_seconds = week_sec
        self.shimmer_phase = shimmer
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        hit = -1
        for i, rect in enumerate(self._bar_rects):
            if rect.contains(pos):
                hit = i
                break
        if hit != self._hover_idx:
            self._hover_idx = hit
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._hover_idx != -1:
            self._hover_idx = -1
            self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._scale
        w = float(self.width())
        is_today_view = self.view_mode == "today"

        # Subtle top shimmer header panel
        top_box = QRectF(0, 6 * s, w, 28 * s)
        accent = QColor("#38bdf8") if is_today_view else QColor("#818cf8")
        p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 20))
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 85), 1.0))
        p.drawRoundedRect(top_box, 9 * s, 9 * s)

        if is_today_view:
            start_h = self.hour_bars[0][0] if self.hour_bars else 8
            end_h = self.hour_bars[-1][0] if self.hour_bars else 18
            left_title = f"今日专注时段 ({start_h}:00–{end_h}:00)"
            right_val = format_human_duration(self.today_seconds)
        else:
            left_title = "本周每日专注"
            right_val = f"共 {self.week_seconds / 3600.0:.1f} 小时"

        p.setFont(make_font("Microsoft YaHei UI", int(round(11 * s)), bold=True))
        draw_crisp_text(p, QRectF(10 * s, 6 * s, w * 0.64, 28 * s), Qt.AlignmentFlag.AlignVCenter, left_title, QColor("#f8fafc"))

        p.setFont(make_font("Segoe UI", int(round(11 * s)), bold=True))
        draw_crisp_text(
            p,
            QRectF(w * 0.56, 6 * s, w * 0.44 - 10 * s, 28 * s),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            right_val,
            QColor("#bae6fd") if is_today_view else QColor("#e0e7ff"),
        )

        # Thin flowing light shimmer line at bottom of header strip
        bar_clip = QPainterPath()
        line_rect = QRectF(8 * s, top_box.bottom() - 2.0 * s, w - 16 * s, 2.0 * s)
        bar_clip.addRoundedRect(line_rect, 1.0 * s, 1.0 * s)
        p.fillPath(bar_clip, QColor(accent.red(), accent.green(), accent.blue(), 55))
        sweep_x = line_rect.left() - 30 * s + (line_rect.width() + 60 * s) * (self.shimmer_phase % 1.0)
        p.save()
        p.setClipPath(bar_clip)
        sh = QLinearGradient(sweep_x - 24 * s, 0, sweep_x + 24 * s, 0)
        sh.setColorAt(0.0, QColor(255, 255, 255, 0))
        sh.setColorAt(0.5, QColor(255, 255, 255, 190))
        sh.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sh)
        p.drawRect(line_rect)
        p.restore()

        # Chart area: hourly bars (today) OR 7-day bars (week)
        chart_top = 60.0 * s
        track_h = 68.0 * s

        if is_today_view:
            items = [(f"{h}", sec, is_cur, f"{h:02d}:00 · {sec // 60} 分钟") for h, sec, is_cur in self.hour_bars]
            count = len(items)
            track_w = max(8.0 * s, min(14.0 * s, (w / max(1, count)) * 0.50))
            max_sec = max([it[1] for it in items] + [1800])  # scale cleanly up to 30m..60m
            label_px = 9 if count > 11 else 10
        else:
            items = [(lbl, sec, is_td, f"周{lbl} · {format_human_duration(sec)}") for lbl, sec, is_td in self.week_bars]
            count = len(items)
            track_w = 16.0 * s
            max_sec = max([it[1] for it in items] + [60])
            label_px = 11

        slot_w = w / max(1, count)
        self._bar_rects = []

        for i, (label, sec, is_cur, _tip) in enumerate(items):
            cx = slot_w * (i + 0.5)
            x = cx - track_w / 2.0
            track_rect = QRectF(x, chart_top, track_w, track_h)
            self._bar_rects.append(QRectF(slot_w * i, chart_top - 10 * s, slot_w, track_h + 30 * s))

            stagger_step = min(0.06, 0.45 / max(1, count))
            stagger_start = i * stagger_step
            local_t = max(0.0, min(1.0, (self.rise_progress - stagger_start) / max(0.01, 1.0 - stagger_start)))
            c1 = 1.35
            c3 = c1 + 1.0
            eased = 1.0 + c3 * ((local_t - 1.0) ** 3) + c1 * ((local_t - 1.0) ** 2) if local_t < 1.0 else 1.0
            eased = max(0.0, eased)

            hovered = i == self._hover_idx
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 32 if hovered else 15))
            p.drawRoundedRect(track_rect, track_w / 2.0, track_w / 2.0)

            if sec > 0 and eased > 0.01:
                target_h = max(8.0 * s, track_h * min(1.0, sec / max_sec))
                bar_h = min(track_h, target_h * eased)
                bar_w = track_w + (2.0 * s if hovered else 0.0)
                bx = cx - bar_w / 2.0
                bar_rect = QRectF(bx, chart_top + track_h - bar_h, bar_w, bar_h)

                glow_alpha = 88 if hovered else (48 if is_cur else 26)
                p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), glow_alpha))
                p.drawRoundedRect(bar_rect.adjusted(-2.2 * s, -2.2 * s, 2.2 * s, 2.2 * s), (bar_w + 4.4 * s) / 2.0, (bar_w + 4.4 * s) / 2.0)

                bg = QLinearGradient(bar_rect.topLeft(), bar_rect.bottomLeft())
                if is_today_view:
                    bg.setColorAt(0.0, QColor("#e0f2fe" if (is_cur or hovered) else "#7dd3fc"))
                    bg.setColorAt(1.0, QColor("#38bdf8" if not hovered else "#6366f1"))
                else:
                    bg.setColorAt(0.0, QColor("#e0e7ff" if (is_cur or hovered) else "#93c5fd"))
                    bg.setColorAt(1.0, QColor("#818cf8" if (is_cur or hovered) else "#38bdf8"))
                p.setBrush(bg)
                p.drawRoundedRect(bar_rect, bar_w / 2.0, bar_w / 2.0)

            p.setFont(make_font("Segoe UI" if is_today_view else "Microsoft YaHei UI", int(round(label_px * s)), bold=True))
            lbl_col = QColor("#ffffff") if hovered else (QColor("#7dd3fc") if is_cur else QColor("#cbd5e1"))
            draw_crisp_text(p, QRectF(slot_w * i, chart_top + track_h + 6 * s, slot_w, 16 * s), Qt.AlignmentFlag.AlignCenter, label, lbl_col)

        # Inline floating tooltip pill cleanly above the chart bars
        if 0 <= self._hover_idx < count:
            tip_text = items[self._hover_idx][3]
            cx = slot_w * (self._hover_idx + 0.5)
            tip_w = 104.0 * s
            tip_h = 19.0 * s
            tx = max(2.0, min(w - tip_w - 2.0, cx - tip_w / 2.0))
            ty = 38.0 * s
            tip_rect = QRectF(tx, ty, tip_w, tip_h)
            p.setBrush(QColor(11, 17, 30, 238))
            p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 170), 1.0))
            p.drawRoundedRect(tip_rect, 9.5 * s, 9.5 * s)
            p.setFont(make_font("Microsoft YaHei UI", int(round(10 * s)), QFont.Weight.DemiBold))
            p.setPen(QColor("#ffffff"))
            p.drawText(tip_rect, Qt.AlignmentFlag.AlignCenter, tip_text)


class MiniPillView(QWidget):
    """Translucent Dynamic-Island capsule pill with breathing dot & diagonal outward expand arrows."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.state = WorkState.WORKING
        self.time_text = "0m"
        self.progress = 1.0
        self.phase = 0.0
        self._hovered = False
        self._scale = 1.0
        self._opacity = 0.78
        self.set_scale(1.0)

    def set_opacity(self, opacity: float) -> None:
        self._opacity = max(MIN_OPACITY, min(MAX_OPACITY, float(opacity)))
        self.update()

    def set_scale(self, s: float) -> None:
        self._scale = s
        self.setFixedSize(
            int(round((BASE_PILL_W + BASE_PILL_PAD * 2) * s)),
            int(round((BASE_PILL_H + BASE_PILL_PAD * 2) * s)),
        )
        self.update()

    def set_display(self, state: WorkState, time_text: str, progress: float, phase: float) -> None:
        self.state = state
        self.time_text = time_text
        self.progress = max(0.0, min(1.0, progress))
        self.phase = phase
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._scale

        pad = BASE_PILL_PAD * s
        rect = QRectF(pad, pad, self.width() - pad * 2, self.height() - pad * 2)
        radius = rect.height() / 2.0

        if self.state == WorkState.RESTING:
            c1, c2 = QColor("#10b981"), QColor("#5eead4")
            dot_c = QColor("#34d399")
            border_c = QColor(52, 211, 153, 215 if self._hovered else 155)
            state_label = "休息中"
            label_c = QColor("#ecfdf5")
        elif self.state == WorkState.WORKING:
            c1, c2 = QColor("#38bdf8"), QColor("#818cf8")
            dot_c = QColor("#38bdf8")
            border_c = QColor(56, 189, 248, 225 if self._hovered else 165)
            state_label = "工作中"
            label_c = QColor("#ffffff")
        else:
            c1, c2 = QColor("#475569"), QColor("#64748b")
            dot_c = QColor("#94a3b8")
            border_c = QColor(148, 163, 184, 140 if self._hovered else 95)
            state_label = "已离开"
            label_c = QColor("#cbd5e1")

        # Soft floating shadow + state glow
        for step, alpha in ((6, 18), (3, 34)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(2, 6, 20, alpha))
            st = step * s
            p.drawRoundedRect(rect.adjusted(-st * 0.5, -st * 0.2, st * 0.5, st * 0.7), radius + st * 0.4, radius + st * 0.4)

        if self.state != WorkState.AWAY:
            glow_c = QColor(c1)
            glow_c.setAlpha(52 if self._hovered else 28)
            p.setBrush(glow_c)
            p.drawRoundedRect(rect.adjusted(-2.2 * s, -2.2 * s, 2.2 * s, 2.2 * s), radius + 2.2 * s, radius + 2.2 * s)

        # Configurable deeper obsidian smoked glass background
        base_a = int(round(self._opacity * 255))
        a1 = min(252, base_a + (14 if self._hovered else -4))
        a2 = min(255, base_a + (20 if self._hovered else 6))
        bg_grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        bg_grad.setColorAt(0.0, QColor(14, 21, 36, max(95, a1)))
        bg_grad.setColorAt(1.0, QColor(7, 11, 20, max(105, a2)))

        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, radius, radius)
        p.fillPath(clip_path, bg_grad)

        p.save()
        p.setClipPath(clip_path)
        top_shine = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.top() + 14 * s)
        top_shine.setColorAt(0.0, QColor(255, 255, 255, 36))
        top_shine.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(top_shine)
        p.drawRect(QRectF(rect.left(), rect.top(), rect.width(), 14 * s))

        if self.progress > 0.01:
            bar_grad = QLinearGradient(rect.left(), rect.bottom(), rect.right(), rect.bottom())
            bar_grad.setColorAt(0.0, c1)
            bar_grad.setColorAt(1.0, c2)
            p.setBrush(bar_grad)
            p.drawRect(QRectF(rect.left(), rect.bottom() - 2.3 * s, rect.width() * self.progress, 2.3 * s))
        p.restore()

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(border_c, 1.2))
        p.drawRoundedRect(rect, radius, radius)

        # Left breathing dot
        dot_cx = rect.left() + 16.5 * s
        dot_cy = rect.center().y()
        if self.state != WorkState.AWAY:
            pulse = self.phase % 1.0
            ripple_r = (3.4 + pulse * 5.6) * s
            ripple_c = QColor(dot_c)
            ripple_c.setAlpha(int((1.0 - pulse) * 150))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ripple_c)
            p.drawEllipse(QPointF(dot_cx, dot_cy), ripple_r, ripple_r)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dot_c)
        p.drawEllipse(QPointF(dot_cx, dot_cy), 3.6 * s, 3.6 * s)

        p.setFont(make_font("Microsoft YaHei UI", int(round(11 * s)), bold=True))
        draw_crisp_text(
            p,
            QRectF(dot_cx + 8 * s, rect.top(), 46 * s, rect.height() - 1),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            state_label,
            label_c,
        )

        p.setFont(make_font("Segoe UI", int(round((12 if len(self.time_text) <= 5 else 11) * s)), bold=True))
        draw_crisp_text(
            p,
            QRectF(rect.left() + 64 * s, rect.top(), 58 * s, rect.height() - 1),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            self.time_text,
            QColor("#ffffff") if self.state != WorkState.AWAY else QColor("#e2e8f0"),
        )

        # Right diagonal outward expand arrows (not < >)
        ax = rect.right() - 17.5 * s
        ay = rect.center().y()
        arrow_col = QColor("#ffffff") if self._hovered else QColor("#94a3b8")
        draw_diagonal_arrows(p, ax, ay, 11.5 * s, outward=True, color=arrow_col, shift=1.1 * s if self._hovered else 0.0)


class ObsidianCardPanel(QWidget):
    """Translucent smoked-glass card with adjustable glass opacity & hover edge highlight."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = WorkState.WORKING
        self._scale = 1.0
        self._opacity = 0.78
        self.resize_edge: str = ""

    def set_scale(self, s: float) -> None:
        self._scale = s
        self.update()

    def set_opacity(self, opacity: float) -> None:
        self._opacity = max(MIN_OPACITY, min(MAX_OPACITY, float(opacity)))
        self.update()

    def set_state(self, state: WorkState) -> None:
        if state != self.state:
            self.state = state
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._scale
        pad = BASE_SHADOW_PAD * s
        rad = 24.0 * s

        rect = QRectF(pad, pad, self.width() - pad * 2, self.height() - pad * 2)

        # Layered floating shadow
        for step, alpha in ((10, 16), (6, 26), (3, 40)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(2, 6, 18, alpha))
            st = step * s
            s_rect = rect.adjusted(-st * 0.5, -st * 0.25, st * 0.5, st * 0.8)
            p.drawRoundedRect(s_rect, rad + st * 0.3, rad + st * 0.3)

        clip = QPainterPath()
        clip.addRoundedRect(rect, rad, rad)

        # Rich deeper obsidian glass base so light/white desktop windows never wash it out
        base_a = int(round(self._opacity * 255))
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, QColor(14, 21, 36, max(95, min(250, base_a - 6))))
        grad.setColorAt(0.5, QColor(9, 14, 25, max(102, min(253, base_a + 2))))
        grad.setColorAt(1.0, QColor(6, 10, 19, max(110, min(255, base_a + 10))))
        p.fillPath(clip, grad)

        p.save()
        p.setClipPath(clip)
        frost = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.top() + 90 * s))
        frost.setColorAt(0.0, QColor(255, 255, 255, 20))
        frost.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(frost)
        p.drawRect(rect)

        if self.state == WorkState.RESTING:
            aura_c = QColor(16, 185, 129, 36)
        elif self.state == WorkState.WORKING:
            aura_c = QColor(56, 189, 248, 34)
        else:
            aura_c = QColor(100, 116, 139, 14)

        aura = QRadialGradient(rect.center().x(), rect.top() + 26 * s, 185 * s)
        aura.setColorAt(0.0, aura_c)
        aura.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(aura)
        p.drawRect(rect)

        shine = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.top())
        shine.setColorAt(0.0, QColor(255, 255, 255, 0))
        shine.setColorAt(0.22, QColor(255, 255, 255, 48))
        shine.setColorAt(0.5, QColor(255, 255, 255, 76))
        shine.setColorAt(0.78, QColor(255, 255, 255, 48))
        shine.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(QPen(shine, 1.25))
        p.drawLine(QPointF(rect.left() + rad, rect.top() + 1.0), QPointF(rect.right() - rad, rect.top() + 1.0))
        p.restore()

        border_col = QColor(56, 189, 248, 125) if self.resize_edge else QColor(255, 255, 255, 36)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(border_col, 1.25 if self.resize_edge else 1.05))
        p.drawRoundedRect(rect, rad, rad)


class DeskFocusWindow(QWidget):
    """Translucent scalable desktop focus widget with tactile controls & minimal tray."""

    def __init__(self, tracker: FocusTracker, script_path: Path) -> None:
        super().__init__()
        self.tracker = tracker
        self.script_path = script_path
        self._dragging = False
        self._drag_moved = False
        self._resize_edge = ""
        self._resize_start_global = QPoint()
        self._resize_start_scale = 1.0
        self._resize_start_rect = QRectF()
        self._drag_press_global = QPoint()
        self._drag_origin_window = QPoint()

        self._settings_open = False
        self._stats_open = False
        self._drawer_ratio = 0.0
        self._active_drawer_focus = "today"
        self._anim_phase = 0.0
        self._scale = max(MIN_SCALE, min(MAX_SCALE, float(self.tracker.data.scale)))
        self._opacity = max(MIN_OPACITY, min(MAX_OPACITY, float(self.tracker.data.opacity)))

        self.setWindowTitle("MiniPomodoro")
        self.setMouseTracking(True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._build_ui()
        self._setup_animations()
        self._setup_tray()
        self._apply_opacity(self._opacity, save=False)
        self._apply_scale(self._scale, save=False)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

        self._fx_timer = QTimer(self)
        self._fx_timer.setInterval(33)
        self._fx_timer.timeout.connect(self._on_fx_frame)
        self._fx_timer.start()

        self._apply_mode(self.tracker.data.collapsed, initial=True, animate=False)
        self._refresh_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.pill_view = MiniPillView(self)
        root.addWidget(self.pill_view, alignment=Qt.AlignmentFlag.AlignCenter)

        self.card_view = ObsidianCardPanel(self)
        self.card_view.setMouseTracking(True)
        self.card_view.installEventFilter(self)
        root.addWidget(self.card_view)

        self.card_layout = QVBoxLayout(self.card_view)
        self.card_layout.setSpacing(10)

        # Top row: breathing status pill + tune + diagonal collapse arrow
        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        self.status_badge = StatusBadgeWidget()
        top_row.addWidget(self.status_badge)
        top_row.addStretch(1)

        self.btn_tune = IconActionButton("tune", "设置")
        self.btn_tune.clicked.connect(self._toggle_tune_bar)
        top_row.addWidget(self.btn_tune)

        self.btn_collapse = IconActionButton("collapse", "缩成小标签")
        self.btn_collapse.clicked.connect(lambda: self._apply_mode(True, animate=True))
        top_row.addWidget(self.btn_collapse)

        self.card_layout.addLayout(top_row)

        # Clean 3-row tune bar: 离开(无操作暂停) / 休息 / 透明度
        self.tune_bar = QWidget()
        self.tune_bar.setVisible(False)
        self.tune_bar.setStyleSheet(
            "QWidget#tuneBar { background: rgba(10,15,28,0.92); border: 1px solid rgba(255,255,255,0.16); border-radius: 12px; }"
            "QLabel { border: none; background: transparent; color: #f1f5f9; font-size: 11px; font-weight: 700; }"
            "QSlider { border: none; background: transparent; }"
            "QSpinBox { background: #141e33; color: #ffffff; border: 1px solid #3b4f70; border-radius: 6px; "
            "padding: 2px 4px; font-size: 11px; font-weight: 700; min-width: 42px; }"
            'QPushButton[class="step"] { background: #1c2a45; color: #e2e8f0; border: 1px solid #3b4f70; '
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 0; }"
            'QPushButton[class="step"]:hover { background: #26395b; color: #ffffff; }'
            "QSlider::groove:horizontal { height: 5px; border-radius: 2px; background: rgba(255,255,255,0.18); }"
            "QSlider::sub-page:horizontal { height: 5px; border-radius: 2px; background: #38bdf8; }"
            "QSlider::handle:horizontal { width: 13px; height: 13px; margin: -4px 0; border-radius: 6px; "
            "background: #ffffff; border: 2px solid #38bdf8; }"
        )
        self.tune_bar.setObjectName("tuneBar")
        tune_vbox = QVBoxLayout(self.tune_bar)
        tune_vbox.setContentsMargins(12, 8, 12, 8)
        tune_vbox.setSpacing(7)

        def make_stepper(cb, text: str) -> QPushButton:
            btn = QPushButton(text)
            btn.setProperty("class", "step")
            btn.setFixedSize(22, 22)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(cb)
            return btn

        row1 = QHBoxLayout()
        row1.setSpacing(5)
        lbl_idle = QLabel("离开 (无操作暂停)")
        lbl_idle.setStyleSheet("color: #e2e8f0; font-size: 11px;")
        row1.addWidget(lbl_idle)
        row1.addStretch(1)
        self.spin_idle = QSpinBox()
        self.spin_idle.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.spin_idle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin_idle.setRange(1, 60)
        self.spin_idle.setValue(self.tracker.data.idle_minutes)
        self.spin_idle.setSuffix("分")
        self.spin_idle.valueChanged.connect(self._on_threshold_changed)
        row1.addWidget(make_stepper(lambda: self.spin_idle.setValue(self.spin_idle.value() - 1), "-"))
        row1.addWidget(self.spin_idle)
        row1.addWidget(make_stepper(lambda: self.spin_idle.setValue(self.spin_idle.value() + 1), "+"))
        tune_vbox.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(5)
        lbl_break = QLabel("休息")
        lbl_break.setStyleSheet("color: #e2e8f0; font-size: 11px;")
        row2.addWidget(lbl_break)
        row2.addStretch(1)
        self.spin_break = QSpinBox()
        self.spin_break.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.spin_break.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin_break.setRange(1, 60)
        self.spin_break.setValue(self.tracker.data.break_minutes)
        self.spin_break.setSuffix("分")
        self.spin_break.valueChanged.connect(self._on_threshold_changed)
        row2.addWidget(make_stepper(lambda: self.spin_break.setValue(self.spin_break.value() - 1), "-"))
        row2.addWidget(self.spin_break)
        row2.addWidget(make_stepper(lambda: self.spin_break.setValue(self.spin_break.value() + 1), "+"))
        tune_vbox.addLayout(row2)

        row3 = QHBoxLayout()
        row3.setSpacing(8)
        lbl_op = QLabel("透明度")
        lbl_op.setStyleSheet("color: #e2e8f0; font-size: 11px;")
        row3.addWidget(lbl_op)
        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setRange(int(round(MIN_OPACITY * 100)), int(round(MAX_OPACITY * 100)))
        self.slider_opacity.setValue(int(round(self._opacity * 100)))
        self.slider_opacity.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slider_opacity.valueChanged.connect(self._on_opacity_slider_changed)
        self.slider_opacity.sliderReleased.connect(lambda: self.tracker.save())
        row3.addWidget(self.slider_opacity, 1)
        self.lbl_opacity_val = QLabel(f"{int(round(self._opacity * 100))}%")
        self.lbl_opacity_val.setFixedWidth(34)
        self.lbl_opacity_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_opacity_val.setStyleSheet("color: #7dd3fc; font-size: 11px; font-weight: 600;")
        row3.addWidget(self.lbl_opacity_val)
        tune_vbox.addLayout(row3)

        self.card_layout.addWidget(self.tune_bar)

        # Center hero breathing ring
        self.hero_ring = HeroRingWidget()
        self.card_layout.addWidget(self.hero_ring, alignment=Qt.AlignmentFlag.AlignCenter)

        # Dual tactile action buttons: 工作中 + 休息 10m
        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)
        self.btn_work = TactileActionButton("工作中", "#38bdf8", "#60a5fa", "#051c2e", "work")
        self.btn_work.clicked.connect(self._on_work_clicked)
        self.btn_rest = TactileActionButton("休息 10m", "#10b981", "#34d399", "#04281b", "rest")
        self.btn_rest.clicked.connect(self._on_rest_clicked)
        actions_row.addWidget(self.btn_work, 1)
        actions_row.addWidget(self.btn_rest, 1)
        self.card_layout.addLayout(actions_row)

        # Interactive 3-segment bottom dock: 今日 | 本周 | 明细 ⌄
        self.stats_dock = StatsDockBar()
        self.stats_dock.segment_clicked.connect(self._on_dock_segment_clicked)
        self.card_layout.addWidget(self.stats_dock)

        # Collapsible animated stats drawer
        self.drawer_clip = QWidget()
        self.drawer_clip.setFixedHeight(0)
        drawer_layout = QVBoxLayout(self.drawer_clip)
        drawer_layout.setContentsMargins(0, 0, 0, 0)
        drawer_layout.setSpacing(0)
        self.stats_drawer = DailyStatsDrawerWidget()
        drawer_layout.addWidget(self.stats_drawer)
        self.card_layout.addWidget(self.drawer_clip)

    def _setup_animations(self) -> None:
        self._drawer_anim = QVariantAnimation(self)
        self._drawer_anim.setDuration(280)
        self._drawer_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._drawer_anim.valueChanged.connect(self._on_drawer_ratio_step)

        self._opacity_anim = QVariantAnimation(self)
        self._opacity_anim.setDuration(190)
        self._opacity_anim.setStartValue(0.35)
        self._opacity_anim.setEndValue(1.0)
        self._opacity_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._opacity_anim.valueChanged.connect(lambda v: self.setWindowOpacity(float(v)))

    def _on_drawer_ratio_step(self, val) -> None:
        self._drawer_ratio = max(0.0, min(1.0, float(val)))
        h = int(round(BASE_DRAWER_H * self._scale * self._drawer_ratio))
        self.drawer_clip.setFixedHeight(h)
        self.stats_dock.set_drawer_state(180.0 * self._drawer_ratio, self._stats_open, self._active_drawer_focus)
        if not self.tracker.data.collapsed:
            self._relayout_window_geometry()

    def _on_dock_segment_clicked(self, segment: str) -> None:
        if self._stats_open and self._active_drawer_focus == segment:
            self._set_stats_open(False, segment)
            return
        self._active_drawer_focus = segment
        if not self._stats_open:
            self._set_stats_open(True, segment)
        else:
            self.stats_dock.set_drawer_state(180.0 * self._drawer_ratio, True, segment)
            self.stats_drawer.play_open_animation(segment)

    def _set_stats_open(self, open_drawer: bool, focus_section: str = "today") -> None:
        self._stats_open = open_drawer
        self._active_drawer_focus = focus_section
        self._drawer_anim.stop()
        self._drawer_anim.setStartValue(self._drawer_ratio)
        self._drawer_anim.setEndValue(1.0 if open_drawer else 0.0)
        self._drawer_anim.start()
        if open_drawer:
            self.stats_drawer.play_open_animation(focus_section)

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(create_tray_icon(), self)
        self.tray.setToolTip("MiniPomodoro")
        self.tray.activated.connect(self._on_tray_activated)

        # Minimal system tray menu: ONLY Autostart + Quit per user preference.
        menu = QMenu(self)
        self.act_autostart = QAction("开机自启", self)
        self.act_autostart.setCheckable(True)
        self.act_autostart.setChecked(is_autostart_enabled())
        self.act_autostart.triggered.connect(self._on_toggle_autostart)
        menu.addAction(self.act_autostart)

        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._apply_mode(not self.tracker.data.collapsed, animate=True)
            self.raise_()
            self.activateWindow()

    def _on_toggle_autostart(self, checked: bool) -> None:
        ok = set_autostart_enabled(checked, self.script_path)
        if not ok:
            self.act_autostart.setChecked(is_autostart_enabled())

    def _toggle_tune_bar(self) -> None:
        self._settings_open = not self._settings_open
        self.btn_tune.set_active(self._settings_open)
        self.tune_bar.setVisible(self._settings_open)
        self._relayout_window_geometry()

    def _on_opacity_slider_changed(self, value: int) -> None:
        self._apply_opacity(value / 100.0, save=False)

    def _apply_opacity(self, opacity: float, save: bool = True) -> None:
        val = round(max(MIN_OPACITY, min(MAX_OPACITY, float(opacity))), 2)
        self._opacity = val
        self.tracker.data.opacity = val
        self.lbl_opacity_val.setText(f"{int(round(val * 100))}%")
        if self.slider_opacity.value() != int(round(val * 100)):
            self.slider_opacity.blockSignals(True)
            self.slider_opacity.setValue(int(round(val * 100)))
            self.slider_opacity.blockSignals(False)
        self.card_view.set_opacity(val)
        self.pill_view.set_opacity(val)
        if save:
            self.tracker.save()

    def _step_scale(self, delta: float) -> None:
        self._apply_scale(self._scale + delta, save=True)

    def _apply_scale(self, new_scale: float, save: bool = True, relayout: bool = True) -> None:
        s = round(max(MIN_SCALE, min(MAX_SCALE, float(new_scale))), 2)
        self._scale = s
        self.tracker.data.scale = s

        pad = int(round(BASE_SHADOW_PAD * s))
        mx = pad + int(round(20 * s))
        my = pad + int(round(16 * s))
        self.card_layout.setContentsMargins(mx, my, mx, my)
        self.card_layout.setSpacing(max(6, int(round(10 * s))))

        self.card_view.set_scale(s)
        self.pill_view.set_scale(s)
        self.status_badge.set_scale(s)
        self.btn_tune.set_scale(s)
        self.btn_collapse.set_scale(s)
        self.hero_ring.set_scale(s)
        self.btn_work.set_scale(s)
        self.btn_rest.set_scale(s)
        self.stats_dock.set_scale(s)
        self.stats_drawer.set_scale(s)
        self.tune_bar.setFixedHeight(max(92, int(round(BASE_TUNE_H * min(1.15, max(0.95, s))))))
        self.drawer_clip.setFixedHeight(int(round(BASE_DRAWER_H * s * self._drawer_ratio)))

        if relayout:
            self._relayout_window_geometry()
        if save:
            self.tracker.save()

    def _on_threshold_changed(self) -> None:
        self.tracker.set_thresholds(self.spin_idle.value(), self.spin_break.value())
        self._refresh_ui()

    def _on_work_clicked(self) -> None:
        self.tracker.resume_work()
        self._refresh_ui()

    def _on_rest_clicked(self) -> None:
        if self.tracker.state == WorkState.RESTING:
            self.tracker.stop_break(completed=False)
        else:
            self.tracker.start_break()
        self._refresh_ui()

    def _on_tick(self) -> None:
        self.tracker.tick()
        self._refresh_ui()

    def _on_fx_frame(self) -> None:
        if self.tracker.state == WorkState.AWAY and self._drawer_anim.state() == QVariantAnimation.State.Stopped:
            return
        self._anim_phase = (self._anim_phase + 0.014) % 1000.0
        st = self.tracker.state
        if self.tracker.data.collapsed:
            self.pill_view.phase = self._anim_phase
            self.pill_view.update()
        else:
            self.status_badge.set_state(st, self._anim_phase)
            self.hero_ring.phase = self._anim_phase
            self.hero_ring.update()
            if self._drawer_ratio > 0.01:
                self.stats_drawer.shimmer_phase = self._anim_phase * 0.65
                self.stats_drawer.update()

    def _refresh_ui(self) -> None:
        st = self.tracker.state
        today_sec = self.tracker.today_seconds
        week_sec = self.tracker.week_seconds

        self.card_view.set_state(st)
        self.status_badge.set_state(st, self._anim_phase)

        if st == WorkState.RESTING:
            self.btn_work.set_state(False, "回到工作")
            self.btn_rest.set_state(True, "结束休息")
            rem = self.tracker.break_remaining_seconds
            total = max(1, self.tracker.break_total_seconds)
            progress = rem / total
            self.hero_ring.set_display(st, progress, format_ms(rem), "休息中", self._anim_phase)
            self.pill_view.set_display(st, format_ms(rem), progress, self._anim_phase)
        else:
            self.btn_work.set_state(st == WorkState.WORKING, "工作中" if st == WorkState.WORKING else "继续工作")
            self.btn_rest.set_state(False, f"休息 {self.tracker.data.break_minutes}m")
            if st == WorkState.WORKING:
                session_min = int(self.tracker.session_seconds // 60)
                sub = (
                    self.tracker.status_notice
                    if self.tracker.status_notice
                    else (f"本轮 {session_min} 分钟" if session_min >= 1 else "今日累计")
                )
            else:
                sub = self.tracker.status_notice or "已暂停"

            hour_progress = ((today_sec % 3600) / 3600.0) if today_sec > 0 else 1.0
            if today_sec > 0 and today_sec % 3600 == 0:
                hour_progress = 1.0
            self.hero_ring.set_display(st, hour_progress, format_hms(today_sec), sub, self._anim_phase)
            self.pill_view.set_display(st, format_compact_work(today_sec), hour_progress, self._anim_phase)

        self.stats_dock.set_summary(format_compact_work(today_sec), f"{week_sec / 3600.0:.1f}h")
        self.stats_drawer.set_data(
            self.tracker.today_hourly_breakdown(),
            self.tracker.week_breakdown(),
            today_sec,
            week_sec,
            self._anim_phase * 0.65,
        )

        tray_state = "工作中" if st == WorkState.WORKING else ("休息中" if st == WorkState.RESTING else "已离开")
        self.tray.setToolTip(f"MiniPomodoro ({tray_state}) · 今日 {format_compact_work(today_sec)}")

    def _current_screen_rect(self):
        if self.tracker.data.anchor_right is not None and self.tracker.data.anchor_bottom is not None:
            probe = QPoint(self.tracker.data.anchor_right - 40, self.tracker.data.anchor_bottom - 20)
            screen = QApplication.screenAt(probe)
            if screen is not None:
                return screen.availableGeometry()
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        return screen.availableGeometry()

    def _relayout_window_geometry(self) -> None:
        collapsed = self.tracker.data.collapsed
        s = self._scale
        pad_card = int(round(BASE_SHADOW_PAD * s))
        pad_pill = int(round(BASE_PILL_PAD * s))

        extra_tune = (self.tune_bar.height() + max(6, int(round(10 * s)))) if (not collapsed and self._settings_open) else 0
        drawer_h = self.drawer_clip.height() if not collapsed else 0
        card_w = int(round(BASE_CARD_W * s)) + pad_card * 2
        card_h = int(round(BASE_CARD_H * s)) + extra_tune + drawer_h + pad_card * 2
        self.card_view.setFixedSize(card_w, card_h)

        target_w = self.pill_view.width() if collapsed else card_w
        target_h = self.pill_view.height() if collapsed else card_h
        self.setFixedSize(target_w, target_h)

        avail = self._current_screen_rect()
        if self.tracker.data.anchor_right is None or self.tracker.data.anchor_bottom is None:
            right_edge = avail.right() - SCREEN_MARGIN
            bottom_edge = avail.bottom() - SCREEN_MARGIN
            self.tracker.data.anchor_right = right_edge
            self.tracker.data.anchor_bottom = bottom_edge
        else:
            right_edge = self.tracker.data.anchor_right
            bottom_edge = self.tracker.data.anchor_bottom

        pad = pad_pill if collapsed else pad_card
        x = right_edge - target_w + pad
        y = bottom_edge - target_h + pad

        min_x = avail.left() + 4 - pad
        max_x = avail.right() - target_w + pad - 4
        min_y = avail.top() + 4 - pad
        max_y = avail.bottom() - target_h + pad - 4
        x = max(min_x, min(max_x, x))
        y = max(min_y, min(max_y, y))
        self.move(int(x), int(y))

    def _apply_mode(self, collapsed: bool, initial: bool = False, animate: bool = False) -> None:
        if not initial:
            self._save_current_anchor()

        self.tracker.data.collapsed = collapsed
        self.pill_view.setVisible(collapsed)
        self.card_view.setVisible(not collapsed)

        self._relayout_window_geometry()
        if animate:
            self._opacity_anim.stop()
            self._opacity_anim.start()
        if not initial:
            self.tracker.save()

    def _save_current_anchor(self) -> None:
        s = self._scale
        pad = int(round((BASE_PILL_PAD if self.tracker.data.collapsed else BASE_SHADOW_PAD) * s))
        self.tracker.data.anchor_right = self.x() + self.width() - pad
        self.tracker.data.anchor_bottom = self.y() + self.height() - pad

    def _reset_to_bottom_right(self) -> None:
        avail = QApplication.primaryScreen().availableGeometry()
        self.tracker.data.anchor_right = avail.right() - SCREEN_MARGIN
        self.tracker.data.anchor_bottom = avail.bottom() - SCREEN_MARGIN
        self._apply_mode(self.tracker.data.collapsed, animate=True)

    def wake_up(self) -> None:
        self._apply_mode(False, animate=True)
        self.show()
        self.raise_()
        self.activateWindow()

    def _detect_resize_edge(self, local_pos: QPointF) -> str:
        """Detect 8-direction resize zones (l, r, t, b, tl, tr, bl, br) along the visible card border."""
        if self.tracker.data.collapsed:
            return ""
        s = self._scale
        pad = BASE_SHADOW_PAD * s
        left = pad
        right = self.width() - pad
        top = pad
        bottom = self.height() - pad
        edge = 10.0 * s
        corner = 18.0 * s
        x, y = local_pos.x(), local_pos.y()

        if not (left - 6 <= x <= right + 6 and top - 6 <= y <= bottom + 6):
            return ""

        near_l = x <= left + edge
        near_r = x >= right - edge
        near_t = y <= top + edge
        near_b = y >= bottom - edge

        if x <= left + corner and y <= top + corner and (near_l or near_t):
            return "tl"
        if x >= right - corner and y <= top + corner and (near_r or near_t):
            return "tr"
        if x <= left + corner and y >= bottom - corner and (near_l or near_b):
            return "bl"
        if x >= right - corner and y >= bottom - corner and (near_r or near_b):
            return "br"
        if near_l:
            return "l"
        if near_r:
            return "r"
        if near_t:
            return "t"
        if near_b:
            return "b"
        return ""

    def _cursor_for_edge(self, edge: str) -> Qt.CursorShape:
        if edge in ("l", "r"):
            return Qt.CursorShape.SizeHorCursor
        if edge in ("t", "b"):
            return Qt.CursorShape.SizeVerCursor
        if edge in ("tl", "br"):
            return Qt.CursorShape.SizeFDiagCursor
        if edge in ("tr", "bl"):
            return Qt.CursorShape.SizeBDiagCursor
        return Qt.CursorShape.ArrowCursor

    def _update_resize_hover(self, local_pos: QPointF) -> None:
        edge = self._detect_resize_edge(local_pos)
        if edge != self.card_view.resize_edge:
            self.card_view.resize_edge = edge
            self.card_view.update()
            cursor = self._cursor_for_edge(edge)
            self.setCursor(cursor)
            self.card_view.setCursor(cursor)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.card_view and not self._resize_edge and not self._dragging:
            if event.type() == QEvent.Type.MouseMove:
                self._update_resize_hover(event.position())
            elif event.type() == QEvent.Type.Leave:
                if self.card_view.resize_edge:
                    self.card_view.resize_edge = ""
                    self.card_view.update()
                    self.setCursor(Qt.CursorShape.ArrowCursor)
                    self.card_view.setCursor(Qt.CursorShape.ArrowCursor)
        return super().eventFilter(watched, event)

    def _compute_card_outer_size(self, s: float) -> tuple[int, int]:
        pad = int(round(BASE_SHADOW_PAD * s))
        extra_tune = (self.tune_bar.height() + max(6, int(round(10 * s)))) if self._settings_open else 0
        drawer_h = int(round(BASE_DRAWER_H * s * self._drawer_ratio))
        return int(round(BASE_CARD_W * s)) + pad * 2, int(round(BASE_CARD_H * s)) + extra_tune + drawer_h + pad * 2

    def wheelEvent(self, event) -> None:  # noqa: N802
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = 0.05 if event.angleDelta().y() > 0 else -0.05
            self._step_scale(delta)
            event.accept()
            return
        super().wheelEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            edge = self._detect_resize_edge(event.position())
            if edge:
                self._resize_edge = edge
                self._resize_start_global = event.globalPosition().toPoint()
                self._resize_start_scale = self._scale
                pad = BASE_SHADOW_PAD * self._scale
                self._resize_start_rect = QRectF(
                    self.x() + pad,
                    self.y() + pad,
                    self.width() - pad * 2,
                    self.height() - pad * 2,
                )
                event.accept()
                return
            self._dragging = True
            self._drag_moved = False
            self._drag_press_global = event.globalPosition().toPoint()
            self._drag_origin_window = self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._resize_edge and (event.buttons() & Qt.MouseButton.LeftButton):
            delta = event.globalPosition().toPoint() - self._resize_start_global
            dx, dy = float(delta.x()), float(delta.y())
            edge = self._resize_edge
            sr = self._resize_start_rect
            s0 = self._resize_start_scale

            scales: list[float] = []
            if "l" in edge:
                scales.append(s0 * max(0.3, (sr.width() - dx) / max(1.0, sr.width())))
            elif "r" in edge:
                scales.append(s0 * max(0.3, (sr.width() + dx) / max(1.0, sr.width())))
            if "t" in edge:
                scales.append(s0 * max(0.3, (sr.height() - dy) / max(1.0, sr.height())))
            elif "b" in edge:
                scales.append(s0 * max(0.3, (sr.height() + dy) / max(1.0, sr.height())))

            new_s = sum(scales) / len(scales) if scales else s0
            self._apply_scale(new_s, save=False, relayout=False)
            w, h = self._compute_card_outer_size(self._scale)
            self.card_view.setFixedSize(w, h)
            self.setFixedSize(w, h)

            pad = int(round(BASE_SHADOW_PAD * self._scale))
            vis_w = w - pad * 2
            vis_h = h - pad * 2

            # Anchor the opposite edge(s) so resizing feels rock-solid in all 8 directions.
            if "l" in edge:
                vis_x = sr.right() - vis_w
            elif "r" in edge:
                vis_x = sr.left()
            else:
                vis_x = sr.center().x() - vis_w / 2.0

            if "t" in edge:
                vis_y = sr.bottom() - vis_h
            elif "b" in edge:
                vis_y = sr.top()
            else:
                vis_y = sr.center().y() - vis_h / 2.0

            avail = self._current_screen_rect()
            wx = max(avail.left() + 4 - pad, min(avail.right() - w + pad - 4, int(round(vis_x - pad))))
            wy = max(avail.top() + 4 - pad, min(avail.bottom() - h + pad - 4, int(round(vis_y - pad))))
            self.move(wx, wy)
            event.accept()
            return

        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            delta = event.globalPosition().toPoint() - self._drag_press_global
            if delta.manhattanLength() > 5:
                self._drag_moved = True
            if self._drag_moved:
                self.move(self._drag_origin_window + delta)
            event.accept()
            return

        self._update_resize_hover(event.position())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._resize_edge:
            self._resize_edge = ""
            self.card_view.resize_edge = ""
            self.card_view.update()
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.card_view.setCursor(Qt.CursorShape.ArrowCursor)
            self._save_current_anchor()
            self.tracker.save()
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            was_drag = self._drag_moved
            self._dragging = False
            self._drag_moved = False
            if was_drag:
                self._save_current_anchor()
                self.tracker.save()
            elif self.tracker.data.collapsed:
                self._apply_mode(False, animate=True)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        act_mode = menu.addAction("展开卡片" if self.tracker.data.collapsed else "缩成小标签")
        act_reset_pos = menu.addAction("回到右下角")
        menu.addSeparator()
        act_quit = menu.addAction("退出")

        chosen = menu.exec(event.globalPos())
        if chosen == act_mode:
            self._apply_mode(not self.tracker.data.collapsed, animate=True)
        elif chosen == act_reset_pos:
            self._reset_to_bottom_right()
        elif chosen == act_quit:
            self._quit_app()

    def _quit_app(self) -> None:
        self._save_current_anchor()
        self.tracker.save()
        self.tray.hide()
        QApplication.quit()
