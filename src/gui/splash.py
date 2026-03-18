# -*- coding: utf-8 -*-
"""Aurora Audio Player - Animated Splash Screen."""

from __future__ import annotations
import math
from typing import Optional
from PyQt6.QtWidgets import QSplashScreen, QApplication
from PyQt6.QtCore import Qt, QTimer, QRect
from PyQt6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QPainterPath,
    QLinearGradient, QRadialGradient, QPixmap,
)


def _detect_theme() -> bool:
    """Return True (dark) or False (light) by reading saved userdata."""
    try:
        import json
        from pathlib import Path
        p = Path.home() / ".aurora" / "userdata.json"
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            return d.get("theme", "dark") == "dark"
    except Exception:
        pass
    return True   # default dark


class AuroraSplash(QSplashScreen):
    """Professional animated splash screen for Aurora. Respects saved theme."""

    def __init__(self, is_dark: Optional[bool] = None):
        W, H = 480, 300
        px = QPixmap(W, H)
        px.fill(Qt.GlobalColor.transparent)
        super().__init__(px, Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint)
        self.setFixedSize(W, H)

        self._is_dark = _detect_theme() if is_dark is None else is_dark
        self._W = W
        self._H = H
        self._phase = 0.0
        self._progress = 0
        self._status_text = "Initializing…"
        self._fade_in_done = False

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(40)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start()

        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(16)
        self._fade_timer.timeout.connect(self._fade_step)
        self._fade_timer.start()

        self.setWindowOpacity(0.0)

    # ------------------------------------------------------------------
    def _fade_step(self):
        op = self.windowOpacity()
        if op < 1.0:
            self.setWindowOpacity(min(1.0, op + 0.06))
        else:
            self._fade_timer.stop()
            self._fade_in_done = True

    def _tick(self):
        self._phase += 0.04
        self._render()

    def set_progress(self, value: int, text: str = ""):
        self._progress = max(0, min(100, value))
        if text:
            self._status_text = text
        self._render()
        QApplication.processEvents()

    def finish_splash(self, window):
        """Fade out then finish."""
        self._anim_timer.stop()
        self._progress = 100
        self._status_text = "Ready"
        self._render()

        fade_out = QTimer(self)

        def _step():
            op = self.windowOpacity()
            if op > 0.0:
                self.setWindowOpacity(max(0.0, op - 0.08))
            else:
                fade_out.stop()
                self.finish(window)

        fade_out.timeout.connect(_step)
        fade_out.start(16)

    # ------------------------------------------------------------------
    def _render(self):
        W, H = self._W, self._H
        dark = self._is_dark
        px = QPixmap(W, H)
        px.fill(Qt.GlobalColor.transparent)

        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        # ── Theme colours ─────────────────────────────────────────────
        if dark:
            bg0, bg1, bg2 = "#0D1117", "#0F1722", "#0A0E1A"
            grid_col      = QColor(255, 255, 255, 5)
            bar_lum       = 140
            sub_col       = QColor(148, 163, 184, 180)   # slate-400
            ver_col       = QColor(100, 116, 139, 150)
            st_col        = QColor(100, 116, 139, 200)
            pb_track_col  = QColor(30, 41, 59, 200)
            border_a0, border_a1 = 80, 60
        else:
            bg0, bg1, bg2 = "#F8FAFC", "#F1F5F9", "#E2E8F0"
            grid_col      = QColor(0, 0, 0, 6)
            bar_lum       = 72
            sub_col       = QColor(71, 85, 105, 200)     # slate-600
            ver_col       = QColor(100, 116, 139, 180)
            st_col        = QColor(100, 116, 139, 220)
            pb_track_col  = QColor(203, 213, 225, 220)
            border_a0, border_a1 = 120, 80

        # ── Background card ───────────────────────────────────────────
        card = QPainterPath()
        card.addRoundedRect(0, 0, W, H, 18, 18)
        bg_grad = QLinearGradient(0, 0, W, H)
        bg_grad.setColorAt(0.0, QColor(bg0))
        bg_grad.setColorAt(0.5, QColor(bg1))
        bg_grad.setColorAt(1.0, QColor(bg2))
        p.fillPath(card, QBrush(bg_grad))

        # ── Subtle grid ───────────────────────────────────────────────
        p.setPen(QPen(grid_col, 1))
        for x in range(0, W, 24):
            p.drawLine(x, 0, x, H)
        for y in range(0, H, 24):
            p.drawLine(0, y, W, y)

        # ── Radial glow (animated) ────────────────────────────────────
        gx = W // 2 + int(math.sin(self._phase) * 40)
        gy = H // 2 + int(math.cos(self._phase * 0.7) * 20)
        glow = QRadialGradient(gx, gy, 160)
        glow.setColorAt(0.0, QColor(32, 178, 170, 28 if dark else 18))
        glow.setColorAt(0.5, QColor(59, 130, 246, 12 if dark else 8))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(0, 0, W, H, QBrush(glow))

        # ── Animated waveform bars ─────────────────────────────────────
        bars, bar_w = 28, 5
        spacing = (W - bars * bar_w) / (bars + 1)
        bar_area_y, bar_max_h = H - 72, 38
        for i in range(bars):
            x = spacing + i * (bar_w + spacing)
            amp = (0.3 + 0.5 * abs(math.sin(self._phase * 1.4 + i * 0.45))
                       + 0.2 * abs(math.sin(self._phase * 0.9 + i * 0.25)))
            bh = max(4, amp * bar_max_h)
            hue = int(175 + i / bars * 40)
            bar_color = QColor.fromHsl(hue, 180, bar_lum, 160)
            p.setPen(Qt.PenStyle.NoPen)
            path = QPainterPath()
            path.addRoundedRect(int(x), int(bar_area_y - bh), bar_w, int(bh), 2, 2)
            p.fillPath(path, QBrush(bar_color))

        # ── Logo ──────────────────────────────────────────────────────
        logo_font = QFont("Segoe UI", 38, QFont.Weight.Bold)
        p.setFont(logo_font)
        logo_grad = QLinearGradient(W // 2 - 80, 70, W // 2 + 80, 120)
        logo_grad.setColorAt(0.0, QColor("#20B2AA"))
        logo_grad.setColorAt(0.5, QColor("#5BB8D4"))
        logo_grad.setColorAt(1.0, QColor("#3B82F6"))
        p.setPen(QPen(QBrush(logo_grad), 1))
        p.drawText(QRect(0, 55, W, 56),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, "Aurora")

        # ── Subtitle ──────────────────────────────────────────────────
        sub_font = QFont("Segoe UI", 10)
        sub_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3.5)
        p.setFont(sub_font); p.setPen(sub_col)
        p.drawText(QRect(0, 118, W, 22),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                   "PROFESSIONAL AUDIO PLAYER")

        # ── Version ───────────────────────────────────────────────────
        p.setFont(QFont("Consolas", 9)); p.setPen(ver_col)
        p.drawText(QRect(0, 140, W, 18),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, "v 2.0.0")

        # ── Progress bar ──────────────────────────────────────────────
        pb_x, pb_y, pb_w, pb_h = 40, H - 38, W - 80, 3
        track_path = QPainterPath()
        track_path.addRoundedRect(pb_x, pb_y, pb_w, pb_h, 2, 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.fillPath(track_path, QBrush(pb_track_col))

        fill_w = int(pb_w * self._progress / 100)
        if fill_w > 0:
            fill_grad = QLinearGradient(pb_x, pb_y, pb_x + fill_w, pb_y)
            fill_grad.setColorAt(0.0, QColor("#20B2AA"))
            fill_grad.setColorAt(1.0, QColor("#3B82F6"))
            fill_path = QPainterPath()
            fill_path.addRoundedRect(pb_x, pb_y, fill_w, pb_h, 2, 2)
            p.fillPath(fill_path, QBrush(fill_grad))
            dot_x = pb_x + fill_w
            dot_glow = QRadialGradient(dot_x, pb_y + 1, 6)
            dot_glow.setColorAt(0.0, QColor(32, 178, 170, 200))
            dot_glow.setColorAt(1.0, QColor(32, 178, 170, 0))
            p.fillRect(dot_x - 6, pb_y - 5, 12, 13, QBrush(dot_glow))

        # ── Status text ───────────────────────────────────────────────
        p.setFont(QFont("Consolas", 9)); p.setPen(st_col)
        p.drawText(QRect(pb_x, pb_y + 8, pb_w, 16),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                   self._status_text)

        # ── Border ────────────────────────────────────────────────────
        p.setBrush(Qt.BrushStyle.NoBrush)
        border_grad = QLinearGradient(0, 0, W, H)
        border_grad.setColorAt(0.0, QColor(32, 178, 170, border_a0))
        border_grad.setColorAt(0.5, QColor(59, 130, 246, border_a0 // 2))
        border_grad.setColorAt(1.0, QColor(32, 178, 170, border_a1))
        p.setPen(QPen(QBrush(border_grad), 1))
        border_path = QPainterPath()
        border_path.addRoundedRect(0.5, 0.5, W - 1, H - 1, 18, 18)
        p.drawPath(border_path)

        p.end()
        self.setPixmap(px)

