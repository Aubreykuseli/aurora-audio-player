# -*- coding: utf-8 -*-
"""Aurora Audio Player - Complete Main Window, all features working."""

from __future__ import annotations
import logging, random, json, os, math, threading, urllib.request
from pathlib import Path
from typing import Optional

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QSlider, QSystemTrayIcon, QMenu, QFileDialog,
    QProgressBar, QStatusBar, QMessageBox, QListWidget,
    QListWidgetItem, QFrame, QScrollArea, QComboBox, QStackedWidget,
    QLineEdit, QTextEdit, QCheckBox, QSpinBox, QFormLayout,
    QGroupBox, QSizePolicy, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog,
    QDialogButtonBox, QInputDialog,
    QProxyStyle, QStyle,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread, QObject, QSize
from PyQt6.QtGui import (
    QKeySequence, QShortcut, QPixmap, QColor, QPainter, QPen,
    QBrush, QFont, QPainterPath, QIcon,
)

from src.core.audio_engine import AudioEngine, PlaybackState
from src.core.playlist_manager import PlaylistManager, Track
from src.core.library_manager import LibraryManager
from src.core.equalizer import EqualizerState, BANDS, PRESETS
from src.utils.settings import Settings
from src.utils.tag_editor import read_tags

log = logging.getLogger(__name__)
SUPPORTED = {".mp3",".wav",".flac",".ogg",".m4a",".aac",".opus",".wma",".aiff",".ape",".wv"}

# ---------------------------------------------------------------------------
# Custom QProxyStyle — paints a crisp white checkmark inside checked indicators
# ---------------------------------------------------------------------------
class AuroraStyle(QProxyStyle):
    """Draws a visible white tick inside QCheckBox checked indicators.
    Everything else delegates to the base style unchanged.
    """
    ACCENT = "#20B2AA"

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_IndicatorCheckBox:
            r = option.rect
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            checked = bool(option.state & QStyle.StateFlag.State_On)
            hover   = bool(option.state & QStyle.StateFlag.State_MouseOver)

            # Box background & border
            if checked:
                fill   = QColor(AuroraStyle.ACCENT)
                border = QColor(AuroraStyle.ACCENT)
            elif hover:
                fill   = QColor(AuroraStyle.ACCENT).darker(300)
                fill.setAlpha(60)
                border = QColor(AuroraStyle.ACCENT)
            else:
                fill   = QColor(15, 25, 41)   # bg_input dark
                border = QColor(32, 178, 170, 160)  # accent dimmed

            painter.setPen(QPen(border, 2))
            painter.setBrush(QBrush(fill))
            painter.drawRoundedRect(r.adjusted(1, 1, -1, -1), 4, 4)

            # White tick mark when checked
            if checked:
                pen = QPen(QColor("white"), 2.2,
                           Qt.PenStyle.SolidLine,
                           Qt.PenCapStyle.RoundCap,
                           Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                cx, cy = r.center().x(), r.center().y()
                w, h = r.width(), r.height()
                path = QPainterPath()
                path.moveTo(cx - w * 0.25, cy)
                path.lineTo(cx - w * 0.05, cy + h * 0.22)
                path.lineTo(cx + w * 0.27, cy - h * 0.22)
                painter.drawPath(path)

            painter.restore()
        else:
            super().drawPrimitive(element, option, painter, widget)

# ---------------------------------------------------------------------------
# SVG-style icon painter (no emoji, no image files needed)
# ---------------------------------------------------------------------------
def _icon_pixmap(name: str, size: int = 20, color: str = "#20B2AA") -> QPixmap:
    """Draw a simple vector icon as QPixmap."""
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(color)
    p.setPen(QPen(c, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QBrush(c))
    s = size
    h = size // 2

    if name == "play":
        path = QPainterPath()
        path.moveTo(s*0.25, s*0.15); path.lineTo(s*0.82, h); path.lineTo(s*0.25, s*0.85); path.closeSubpath()
        p.drawPath(path)
    elif name == "pause":
        p.fillRect(int(s*0.22), int(s*0.15), int(s*0.2), int(s*0.7), c)
        p.fillRect(int(s*0.58), int(s*0.15), int(s*0.2), int(s*0.7), c)
    elif name == "prev":
        p.fillRect(int(s*0.12), int(s*0.15), int(s*0.12), int(s*0.7), c)
        path = QPainterPath(); path.moveTo(s*0.82,s*0.15); path.lineTo(s*0.28,h); path.lineTo(s*0.82,s*0.85); path.closeSubpath()
        p.drawPath(path)
    elif name == "next":
        p.fillRect(int(s*0.76), int(s*0.15), int(s*0.12), int(s*0.7), c)
        path = QPainterPath(); path.moveTo(s*0.18,s*0.15); path.lineTo(s*0.72,h); path.lineTo(s*0.18,s*0.85); path.closeSubpath()
        p.drawPath(path)
    elif name == "shuffle":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(c, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(int(s*.1),int(s*.35),int(s*.4),int(s*.35))
        p.drawLine(int(s*.6),int(s*.65),int(s*.9),int(s*.65))
        p.drawLine(int(s*.1),int(s*.65),int(s*.4),int(s*.65))
        p.drawLine(int(s*.6),int(s*.35),int(s*.9),int(s*.35))
        # arrows
        path = QPainterPath(); path.moveTo(s*.78,s*.22); path.lineTo(s*.9,s*.35); path.lineTo(s*.78,s*.48)
        p.drawPath(path)
        path2 = QPainterPath(); path2.moveTo(s*.78,s*.52); path2.lineTo(s*.9,s*.65); path2.lineTo(s*.78,s*.78)
        p.drawPath(path2)
    elif name == "repeat":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(c, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(int(s*.15),int(s*.2),int(s*.7),int(s*.6), 200*16, 310*16)
        path = QPainterPath(); path.moveTo(s*.72,s*.18); path.lineTo(s*.86,s*.28); path.lineTo(s*.72,s*.42)
        p.drawPath(path)
    elif name == "volume":
        path = QPainterPath(); path.moveTo(s*.12,s*.38); path.lineTo(s*.32,s*.38); path.lineTo(s*.52,s*.22); path.lineTo(s*.52,s*.78); path.lineTo(s*.32,s*.62); path.lineTo(s*.12,s*.62); path.closeSubpath()
        p.drawPath(path)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(int(s*.55),int(s*.28),int(s*.18),int(s*.44), -45*16, 90*16)
        p.drawArc(int(s*.55),int(s*.15),int(s*.32),int(s*.7), -45*16, 90*16)
    elif name == "heart":
        path = QPainterPath()
        path.moveTo(h, s*.75)
        path.cubicTo(s*.0,s*.55, s*.0,s*.25, h,s*.38)
        path.cubicTo(s,s*.25, s,s*.55, h,s*.75)
        p.setPen(QPen(c, 1.5)); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
    elif name == "heart_filled":
        path = QPainterPath()
        path.moveTo(h, s*.75)
        path.cubicTo(s*.0,s*.55, s*.0,s*.25, h,s*.38)
        path.cubicTo(s,s*.25, s,s*.55, h,s*.75)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path)
    elif name == "info":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(int(s*.1),int(s*.1),int(s*.8),int(s*.8))
        p.fillRect(int(h-1),int(s*.42),2,int(s*.32),c)
        p.fillRect(int(h-1),int(s*.25),2,int(s*.12),c)
    elif name == "plus":
        p.fillRect(int(h-1),int(s*.2),2,int(s*.6),c)
        p.fillRect(int(s*.2),int(h-1),int(s*.6),2,c)
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(s*.1,s*.35); path.lineTo(s*.1,s*.8); path.lineTo(s*.9,s*.8); path.lineTo(s*.9,s*.35); path.lineTo(s*.5,s*.35); path.lineTo(s*.4,s*.22); path.lineTo(s*.1,s*.22); path.closeSubpath()
        p.setBrush(QBrush(QColor(color+"44"))); p.drawPath(path)
    elif name == "music":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(int(s*.45),int(s*.2),int(s*.85),int(s*.15))
        p.drawLine(int(s*.45),int(s*.2),int(s*.45),int(s*.72))
        p.drawLine(int(s*.85),int(s*.15),int(s*.85),int(s*.67))
        p.drawEllipse(int(s*.25),int(s*.62),int(s*.22),int(s*.18))
        p.drawEllipse(int(s*.65),int(s*.57),int(s*.22),int(s*.18))
    elif name == "radio":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(int(s*.2),int(s*.2),int(s*.6),int(s*.6), 0, 360*16)
        p.drawArc(int(s*.32),int(s*.32),int(s*.36),int(s*.36), 0, 360*16)
        p.fillRect(int(h-2),int(h-2),4,4,c)
    elif name == "podcast":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(int(s*.3),int(s*.15),int(s*.4),int(s*.45), 0, 360*16)
        p.drawLine(int(h),int(s*.6),int(h),int(s*.85))
        p.drawLine(int(s*.3),int(s*.85),int(s*.7),int(s*.85))
        p.drawArc(int(s*.18),int(s*.1),int(s*.64),int(s*.65), 200*16, 140*16)
    elif name == "playlist":
        p.fillRect(int(s*.1),int(s*.25),int(s*.6),2,c)
        p.fillRect(int(s*.1),int(s*.42),int(s*.6),2,c)
        p.fillRect(int(s*.1),int(s*.59),int(s*.45),2,c)
        p.drawArc(int(s*.62),int(s*.5),int(s*.28),int(s*.35), 0, 360*16)
        p.fillRect(int(s*.88),int(s*.5),2,int(s*.18),c)
    elif name == "settings":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(int(h-s*.12),int(h-s*.12),int(s*.24),int(s*.24))
        for ang in range(0,360,45):
            a=math.radians(ang); cx=h+math.cos(a)*s*.35; cy=h+math.sin(a)*s*.35
            p.fillRect(int(cx-2),int(cy-2),4,4,c)
    elif name == "about":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(int(s*.1),int(s*.1),int(s*.8),int(s*.8))
        p.fillRect(int(h-1),int(s*.38),2,int(s*.36),c)
        p.fillRect(int(h-1),int(s*.22),2,int(s*.12),c)
    elif name == "search":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(int(s*.1),int(s*.1),int(s*.55),int(s*.55))
        p.drawLine(int(s*.58),int(s*.58),int(s*.88),int(s*.88))
    elif name == "delete":
        p.drawLine(int(s*.2),int(s*.2),int(s*.8),int(s*.8))
        p.drawLine(int(s*.8),int(s*.2),int(s*.2),int(s*.8))
    elif name == "download":
        p.fillRect(int(h-1),int(s*.15),2,int(s*.5),c)
        path=QPainterPath(); path.moveTo(s*.28,s*.48); path.lineTo(h,s*.72); path.lineTo(s*.72,s*.48)
        p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(path)
        p.fillRect(int(s*.15),int(s*.78),int(s*.7),2,c)
    elif name == "refresh":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(int(s*.15),int(s*.15),int(s*.7),int(s*.7), 30*16, 300*16)
        path=QPainterPath(); path.moveTo(s*.78,s*.12); path.lineTo(s*.88,s*.28); path.lineTo(s*.68,s*.28)
        p.drawPath(path)
    elif name == "stop":
        p.fillRect(int(s*.2),int(s*.2),int(s*.6),int(s*.6),c)
    elif name == "eq":
        for i,x in enumerate([.15,.32,.49,.66,.83]):
            h2=.2+i*.1
            p.fillRect(int(s*x),int(s*(1-h2-h2)),int(int(s*.1)),int(s*h2*2),c)
    elif name == "sun":
        p.setBrush(QBrush(c)); p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(int(h-s*.18),int(h-s*.18),int(s*.36),int(s*.36))
        p.setPen(QPen(c,1.5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for ang in range(0,360,45):
            a=math.radians(ang)
            x1=h+math.cos(a)*s*.28; y1=h+math.sin(a)*s*.28
            x2=h+math.cos(a)*s*.44; y2=h+math.sin(a)*s*.44
            p.drawLine(int(x1),int(y1),int(x2),int(y2))
    elif name == "moon":
        p.setBrush(QBrush(c)); p.setPen(Qt.PenStyle.NoPen)
        path=QPainterPath()
        path.moveTo(s*.6,s*.15); path.cubicTo(s*.2,s*.2,s*.18,s*.8,s*.6,s*.85)
        path.cubicTo(s*.35,s*.75,s*.35,s*.25,s*.6,s*.15)
        p.drawPath(path)
    elif name == "facebook":
        # Rounded square background
        p.setBrush(QBrush(c)); p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(int(s*.08),int(s*.08),int(s*.84),int(s*.84),int(s*.18),int(s*.18))
        # "f" letter in background color
        p.setPen(QPen(QColor("#0D1117"),max(1,int(s*.14)),Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Vertical bar of f
        p.drawLine(int(s*.50),int(s*.25),int(s*.50),int(s*.82))
        # Top curve of f
        p.drawArc(int(s*.30),int(s*.14),int(s*.40),int(s*.32),0,180*16)
        # Crossbar of f
        p.drawLine(int(s*.32),int(s*.52),int(s*.65),int(s*.52))
    elif name == "linkedin":
        # Rounded square background
        p.setBrush(QBrush(c)); p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(int(s*.08),int(s*.08),int(s*.84),int(s*.84),int(s*.18),int(s*.18))
        bg = QColor("#0D1117")
        pw = max(1,int(s*.13))
        # "in" — dot above i
        p.setBrush(QBrush(bg)); p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(int(s*.20),int(s*.22),pw+1,pw+1)
        # vertical bar i
        p.setPen(QPen(bg,pw,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.drawLine(int(s*.22),int(s*.36),int(s*.22),int(s*.76))
        # vertical bar n
        p.drawLine(int(s*.42),int(s*.36),int(s*.42),int(s*.76))
        # arc top of n
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(int(s*.42),int(s*.28),int(s*.32),int(s*.28),0,-180*16)
        # right bar of n
        p.drawLine(int(s*.74),int(s*.42),int(s*.74),int(s*.76))
    elif name == "github":
        # Octocat-inspired: circle head + base
        p.setBrush(QBrush(c)); p.setPen(Qt.PenStyle.NoPen)
        # Head circle
        p.drawEllipse(int(s*.20),int(s*.10),int(s*.60),int(s*.60))
        # Body trapezoid
        path=QPainterPath()
        path.moveTo(s*.12,s*.90); path.lineTo(s*.88,s*.90)
        path.lineTo(s*.78,s*.62); path.lineTo(s*.22,s*.62)
        path.closeSubpath(); p.drawPath(path)
        # Notch cut-out at top center (the cat ears gap)
        p.setBrush(QBrush(QColor("#0D1117"))); p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(int(s*.38),int(s*.54),int(s*.24),int(s*.18))

    p.end()
    return px

def _btn_icon(name: str, size: int = 20, color: str = "#20B2AA") -> QIcon:
    return QIcon(_icon_pixmap(name, size, color))

# ---------------------------------------------------------------------------
# Stylesheet
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Professional theme palettes
# ---------------------------------------------------------------------------
DARK_THEME = {
    # Slate-900 based — cool dark with teal accent
    "bg_base":        "#0D1117",
    "bg_surface":     "#111827",
    "bg_card":        "#161F2E",
    "bg_sidebar":     "#0B1120",
    "bg_input":       "#0F1929",
    "border":         "#1E2D40",
    "border_focus":   "#20B2AA",
    "accent":         "#20B2AA",   # Light sea green / teal
    "accent_hover":   "#2DD4BF",   # Teal-300
    "accent_dim":     "#134E4A",   # Teal-900
    "accent_muted":   "#0A2E2C",
    "text_primary":   "#E2E8F0",   # Slate-200
    "text_secondary": "#94A3B8",   # Slate-400
    "text_muted":     "#334155",   # Slate-700
    "text_label":     "#475569",   # Slate-600
    "nav_active_bg":  "#0F2033",
    "nav_active_fg":  "#2DD4BF",
    "nav_border":     "#20B2AA",
    "play_btn_start": "#0F766E",   # Teal-700
    "play_btn_end":   "#0D9488",   # Teal-600
    "liked_color":    "#FB7185",   # Rose-400
    "stat_tracks":    "#20B2AA",
    "stat_dur":       "#38BDF8",   # Sky-400
    "stat_fmt":       "#34D399",   # Emerald-400
    "stat_plays":     "#F59E0B",   # Amber-400
    "scrollbar":      "#1E3A4A",
    "logo_color":     "#20B2AA",
    "tag_bg":         "#0A2E2C",
    "tag_fg":         "#2DD4BF",
    "tag_border":     "#134E4A",
}

LIGHT_THEME = {
    # Slate-50 based — clean light with teal accent
    "bg_base":        "#F8FAFC",   # Slate-50
    "bg_surface":     "#FFFFFF",
    "bg_card":        "#FFFFFF",
    "bg_sidebar":     "#F1F5F9",   # Slate-100
    "bg_input":       "#F8FAFC",
    "border":         "#E2E8F0",   # Slate-200
    "border_focus":   "#0F766E",
    "accent":         "#0F766E",   # Teal-700
    "accent_hover":   "#0D9488",   # Teal-600
    "accent_dim":     "#CCFBF1",   # Teal-100
    "accent_muted":   "#F0FDFA",   # Teal-50
    "text_primary":   "#0F172A",   # Slate-900
    "text_secondary": "#334155",   # Slate-700
    "text_muted":     "#94A3B8",   # Slate-400
    "text_label":     "#64748B",   # Slate-500
    "nav_active_bg":  "#F0FDFA",
    "nav_active_fg":  "#0F766E",
    "nav_border":     "#0F766E",
    "play_btn_start": "#0F766E",
    "play_btn_end":   "#0D9488",
    "liked_color":    "#E11D48",   # Rose-600
    "stat_tracks":    "#0F766E",
    "stat_dur":       "#0284C7",   # Sky-600
    "stat_fmt":       "#059669",   # Emerald-600
    "stat_plays":     "#D97706",   # Amber-600
    "scrollbar":      "#CBD5E1",   # Slate-300
    "logo_color":     "#0F766E",
    "tag_bg":         "#F0FDFA",
    "tag_fg":         "#0F766E",
    "tag_border":     "#CCFBF1",
}


def _build_stylesheet(t: dict) -> str:
    """Build QSS from theme dict. No box-sizing (not valid in Qt)."""
    return f"""
QMainWindow, QWidget {{
    background: {t['bg_base']};
    color: {t['text_primary']};
    font-family: "Segoe UI Variable", "Segoe UI", "SF Pro Text", "Inter", system-ui, sans-serif;
    font-size: 13px;
    border: none;
    outline: none;
}}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 6px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {t['scrollbar']}; border-radius: 3px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {t['border_focus']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 6px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {t['scrollbar']}; border-radius: 3px; min-width: 24px; }}
QScrollBar::handle:horizontal:hover {{ background: {t['border_focus']}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
#sidebar {{ background: {t['bg_sidebar']}; border-right: 1px solid {t['border']}; min-width: 220px; max-width: 240px; }}
#logoBox {{ background: {t['bg_sidebar']}; border-bottom: 1px solid {t['border']}; padding: 0 18px; }}
#logoText {{ font-size: 22px; font-weight: 800; color: {t['logo_color']}; letter-spacing: -0.5px; background: transparent; }}
#logoBadge {{ font-size: 9px; color: {t['text_muted']}; font-family: "Consolas", monospace; letter-spacing: 2px; background: transparent; }}
#navBtn {{ background: transparent; border: none; border-left: 3px solid transparent; color: {t['text_label']}; text-align: left; padding: 11px 18px 11px 14px; font-size: 13px; font-weight: 500; }}
#navBtn:hover {{ background: {t['nav_active_bg']}; color: {t['text_secondary']}; border-left-color: {t['accent_dim']}; }}
#navBtn:checked {{ background: {t['nav_active_bg']}; color: {t['nav_active_fg']}; border-left-color: {t['nav_border']}; font-weight: 600; }}
#qLabel {{ font-size: 9px; color: {t['text_muted']}; letter-spacing: 2px; padding: 10px 18px 4px 18px; font-family: "Consolas", monospace; background: transparent; }}
#miniBtn {{ background: {t['bg_card']}; border: 1px solid {t['border']}; color: {t['text_label']}; border-radius: 5px; padding: 5px 12px; font-size: 11px; min-height: 28px; }}
#miniBtn:hover {{ background: {t['accent_muted']}; color: {t['accent_hover']}; border-color: {t['accent_dim']}; }}
#playlist {{ background: transparent; border: none; outline: none; color: {t['text_secondary']}; font-size: 12px; }}
#playlist::item {{ padding: 8px 12px; border-radius: 6px; margin: 1px 5px; }}
#playlist::item:hover {{ background: {t['nav_active_bg']}; }}
#playlist::item:selected {{ background: {t['accent_muted']}; color: {t['nav_active_fg']}; }}
#statBar {{ background: {t['bg_sidebar']}; border-top: 1px solid {t['border']}; padding: 5px 14px; }}
#statTxt {{ font-size: 10px; color: {t['text_muted']}; font-family: "Consolas", monospace; background: transparent; }}
#topBar {{ background: {t['bg_surface']}; border-bottom: 1px solid {t['border']}; padding: 0 22px; min-height: 50px; max-height: 50px; }}
#pageTitle {{ font-size: 15px; font-weight: 700; color: {t['text_secondary']}; background: transparent; }}
#engineLbl {{ font-size: 10px; color: {t['text_muted']}; font-family: "Consolas", monospace; background: transparent; }}
#card {{ background: {t['bg_card']}; border: 1px solid {t['border']}; border-radius: 12px; padding: 20px 22px; }}
#npTitle {{ font-size: 20px; font-weight: 700; color: {t['text_primary']}; background: transparent; }}
#npArtist {{ font-size: 13px; color: {t['text_secondary']}; margin-top: 3px; background: transparent; }}
#npAlbum {{ font-size: 11px; color: {t['text_label']}; font-family: "Consolas", monospace; margin-top: 3px; background: transparent; }}
#fmtTag {{ background: {t['tag_bg']}; color: {t['tag_fg']}; border: 1px solid {t['tag_border']}; border-radius: 4px; padding: 2px 9px; font-size: 9px; font-family: "Consolas", monospace; font-weight: 700; letter-spacing: 1px; max-width: 72px; min-height: 18px; }}
#secLabel {{ font-size: 9px; color: {t['text_muted']}; letter-spacing: 2px; font-family: "Consolas", monospace; background: transparent; }}
#ctrlBtn {{ background: {t['bg_card']}; border: 1px solid {t['border']}; color: {t['text_muted']}; border-radius: 8px; min-width: 38px; max-width: 38px; min-height: 38px; max-height: 38px; padding: 0; }}
#ctrlBtn:hover {{ background: {t['accent_muted']}; border-color: {t['accent_dim']}; color: {t['accent_hover']}; }}
#ctrlBtn:checked {{ background: {t['accent_muted']}; border-color: {t['accent']}; color: {t['accent_hover']}; }}
#playBtn {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {t['play_btn_start']},stop:1 {t['play_btn_end']}); border: none; border-radius: 28px; min-width: 56px; max-width: 56px; min-height: 56px; max-height: 56px; padding: 0; }}
#playBtn:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {t['accent_hover']},stop:1 {t['play_btn_end']}); }}
#actBtn {{ background: {t['bg_card']}; border: 1px solid {t['border']}; color: {t['text_label']}; border-radius: 6px; padding: 6px 16px; font-size: 12px; min-height: 32px; }}
#actBtn:hover {{ background: {t['accent_muted']}; color: {t['accent_hover']}; border-color: {t['accent_dim']}; }}
#actBtn:checked {{ color: {t['liked_color']}; border-color: {t['liked_color']}; background: {t['bg_card']}; }}
QSlider::groove:horizontal {{ height: 4px; background: {t['border']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {t['accent_dim']},stop:1 {t['accent']}); border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; height: 14px; background: {t['accent_hover']}; border-radius: 7px; margin: -5px 0; border: 2px solid {t['bg_card']}; }}
QSlider::groove:vertical {{ width: 4px; background: {t['border']}; border-radius: 2px; }}
QSlider::add-page:vertical {{ background: {t['accent']}; border-radius: 2px; }}
QSlider::handle:vertical {{ height: 13px; width: 13px; background: {t['accent_hover']}; border-radius: 6px; margin: 0 -5px; border: 2px solid {t['bg_card']}; }}
QProgressBar {{ background: {t['border']}; border: none; border-radius: 2px; text-align: center; color: transparent; min-height: 3px; max-height: 3px; }}
QProgressBar::chunk {{ background: {t['accent']}; border-radius: 2px; }}
QComboBox {{ background: {t['bg_input']}; border: 1px solid {t['border']}; color: {t['text_secondary']}; border-radius: 6px; padding: 6px 12px; font-size: 12px; min-height: 32px; }}
QComboBox:focus {{ border-color: {t['border_focus']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {t['bg_card']}; border: 1px solid {t['border_focus']}; color: {t['text_primary']}; selection-background-color: {t['accent_muted']}; selection-color: {t['nav_active_fg']}; outline: none; padding: 4px; }}
QLineEdit, QTextEdit {{ background: {t['bg_input']}; border: 1px solid {t['border']}; color: {t['text_primary']}; border-radius: 6px; padding: 7px 12px; font-size: 13px; selection-background-color: {t['accent_dim']}; }}
QLineEdit:focus, QTextEdit:focus {{ border-color: {t['border_focus']}; background: {t['bg_card']}; }}
QCheckBox {{ spacing: 10px; color: {t['text_secondary']}; font-size: 13px; padding: 5px 2px; background: transparent; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid {t['border_focus']}; border-radius: 5px; background: {t['bg_input']}; }}
QCheckBox::indicator:hover {{ border-color: {t['accent_hover']}; background: {t['accent_muted']}; }}
QCheckBox::indicator:checked {{
    background-color: {t['accent']};
    border-color: {t['accent']};
    image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'><polyline points='2,6 5,9 10,3' stroke='white' stroke-width='2' fill='none' stroke-linecap='round' stroke-linejoin='round'/></svg>");
}}
QCheckBox::indicator:checked:hover {{ background-color: {t['accent_hover']}; border-color: {t['accent_hover']}; }}
QSpinBox {{ background: {t['bg_input']}; border: 1px solid {t['border']}; color: {t['text_primary']}; border-radius: 6px; padding: 6px 10px 6px 10px; font-size: 13px; min-height: 32px; }}
QSpinBox:focus {{ border-color: {t['border_focus']}; }}
QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 22px;
    height: 16px;
    background: {t['bg_surface']};
    border: none;
    border-left: 1px solid {t['border']};
    border-top-right-radius: 5px;
}}
QSpinBox::up-button:hover {{ background: {t['accent_muted']}; border-left-color: {t['accent_dim']}; }}
QSpinBox::up-button:pressed {{ background: {t['accent_dim']}; }}
QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 22px;
    height: 16px;
    background: {t['bg_surface']};
    border: none;
    border-left: 1px solid {t['border']};
    border-bottom-right-radius: 5px;
}}
QSpinBox::down-button:hover {{ background: {t['accent_muted']}; border-left-color: {t['accent_dim']}; }}
QSpinBox::down-button:pressed {{ background: {t['accent_dim']}; }}
QSpinBox::up-arrow {{
    width: 8px; height: 8px;
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 5px solid {t['text_secondary']};
}}
QSpinBox::up-arrow:hover {{ border-bottom-color: {t['accent']}; }}
QSpinBox::up-arrow:disabled {{ border-bottom-color: {t['text_muted']}; }}
QSpinBox::down-arrow {{
    width: 8px; height: 8px;
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {t['text_secondary']};
}}
QSpinBox::down-arrow:hover {{ border-top-color: {t['accent']}; }}
QSpinBox::down-arrow:disabled {{ border-top-color: {t['text_muted']}; }}
QGroupBox {{ background: {t['bg_card']}; border: 1px solid {t['border']}; border-radius: 10px; margin-top: 16px; padding: 20px 18px 18px 18px; font-size: 10px; color: {t['text_muted']}; font-family: "Consolas", monospace; letter-spacing: 1.5px; font-weight: 700; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; padding: 0 10px; left: 16px; background: {t['bg_base']}; color: {t['text_muted']}; }}
QFormLayout QLabel {{ color: {t['text_secondary']}; font-size: 13px; padding-right: 8px; background: transparent; }}
QTableWidget {{ background: {t['bg_card']}; border: 1px solid {t['border']}; gridline-color: {t['border']}; color: {t['text_primary']}; font-size: 12px; outline: none; }}
QTableWidget::item {{ padding: 7px 12px; border: none; background: transparent; }}
QTableWidget::item:selected {{ background: {t['accent_muted']}; color: {t['nav_active_fg']}; }}
QTableWidget::item:hover {{ background: {t['nav_active_bg']}; }}
QHeaderView::section {{ background: {t['bg_surface']}; border: none; border-right: 1px solid {t['border']}; border-bottom: 1px solid {t['border']}; color: {t['text_muted']}; padding: 8px 12px; font-size: 10px; font-family: "Consolas", monospace; letter-spacing: 1px; font-weight: 700; }}
QStatusBar {{ background: {t['bg_surface']}; border-top: 1px solid {t['border']}; color: {t['text_muted']}; font-size: 11px; font-family: "Consolas", monospace; padding: 0 14px; }}
QMessageBox {{ background: {t['bg_card']}; }}
QMessageBox QPushButton {{ background: {t['bg_surface']}; border: 1px solid {t['border_focus']}; color: {t['text_secondary']}; padding: 8px 24px; border-radius: 6px; min-width: 80px; font-size: 13px; }}
QMessageBox QPushButton:hover {{ background: {t['accent_muted']}; color: {t['nav_active_fg']}; }}
QDialog {{ background: {t['bg_card']}; }}
QToolTip {{ background: {t['bg_card']}; border: 1px solid {t['border_focus']}; color: {t['text_primary']}; padding: 6px 12px; border-radius: 6px; font-size: 12px; }}
"""


def _fmt(s: float) -> str:
    s = max(0, int(s)); m, sec = divmod(s, 60); return f"{m}:{sec:02d}"

# ---------------------------------------------------------------------------
# Custom widgets
# ---------------------------------------------------------------------------
class AlbumArt(QWidget):
    def __init__(self, size=124, parent=None):
        super().__init__(parent); self._size=size; self._px=None; self._ang=0.0
        self._is_dark = True
        self.setFixedSize(size,size)
        self._t=QTimer(self); self._t.setInterval(33); self._t.timeout.connect(self._tick)
    def set_theme(self, is_dark: bool): self._is_dark = is_dark; self.update()
    def set_art(self,px): self._px=px; self.update()
    def set_spin(self,v):
        if v: self._t.start()
        else: self._t.stop(); self.update()
    def _tick(self): self._ang=(self._ang+1.5)%360; self.update()
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s,r=self._size,self._size//2
        ring_col   = "#1A2E3A" if self._is_dark else "#C8D8E0"
        disc_outer = "#111F2E" if self._is_dark else "#E0EBF0"
        disc_inner = "#0D1A2A" if self._is_dark else "#D0E2EC"
        hole_col   = "#0D1117" if self._is_dark else "#F8FAFC"
        note_col   = "#1E4A5A" if self._is_dark else "#94A3B8"
        border_col = "#1A3040" if self._is_dark else "#B0C8D8"
        if self._px:
            p.save(); p.translate(r,r)
            if self._t.isActive(): p.rotate(self._ang)
            path=QPainterPath(); path.addEllipse(-r+2,-r+2,s-4,s-4)
            p.setClipPath(path)
            sc=self._px.scaled(s,s,Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(-sc.width()//2,-sc.height()//2,sc); p.restore()
        else:
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QBrush(QColor(disc_outer))); p.drawEllipse(2,2,s-4,s-4)
            for i in range(4,r-6,8):
                p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(QColor(ring_col),1))
                p.drawEllipse(r-i,r-i,i*2,i*2)
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QBrush(QColor(disc_inner))); p.drawEllipse(r-18,r-18,36,36)
            p.setBrush(QBrush(QColor(hole_col))); p.drawEllipse(r-4,r-4,8,8)
            px2=_icon_pixmap("music",22,note_col); p.drawPixmap(r-11,r-11,px2)
        p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(QColor(border_col),2))
        p.drawEllipse(1,1,s-2,s-2); p.end()


class Spectrum(QWidget):
    def __init__(self, bars=42, parent=None):
        super().__init__(parent); self._b=bars; self._v=[0.0]*bars; self._pk=[0.0]*bars
        self._hold=[0]*bars; self._ph=0.0; self._active=False
        self._is_dark = True
        self.setMinimumHeight(54); self.setMaximumHeight(68)
        t=QTimer(self); t.setInterval(50); t.timeout.connect(self._tick); t.start()   # 20 fps — light on CPU
    def set_active(self,v): self._active=v
    def set_theme(self, is_dark: bool): self._is_dark = is_dark; self.update()
    def _tick(self):
        self._ph+=0.06
        for i in range(self._b):
            tgt=(0.25+0.5*abs(math.sin(self._ph+i*.42))+0.18*abs(math.sin(self._ph*.5+i*.2)))*max(.25,1-i/self._b*.6) if self._active else .02
            self._v[i]+=(tgt-self._v[i])*.18
            if self._v[i]>=self._pk[i]: self._pk[i]=self._v[i]; self._hold[i]=22
            else:
                if self._hold[i]>0: self._hold[i]-=1
                else: self._pk[i]=max(0,self._pk[i]-.014)
        self.update()
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        bg = QColor("#0D1117") if self._is_dark else QColor("#F8FAFC")
        p.fillRect(0,0,w,h,bg)
        bw=(w-self._b)/self._b
        bar_lum  = 112 if self._is_dark else 72
        bar_alp  = 185 if self._is_dark else 210
        peak_lum = 192 if self._is_dark else 100
        peak_alp = 205 if self._is_dark else 230
        for i,v in enumerate(self._v):
            x=i*(bw+1); bh=max(2,v*(h-5)); hue=int(168+i/self._b*42)  # teal → cyan
            p.fillRect(int(x),int(h-bh),max(1,int(bw)),int(bh),QBrush(QColor.fromHsl(hue,168,bar_lum,bar_alp)))
            pky=h-self._pk[i]*(h-5)-3
            p.setPen(QPen(QColor.fromHsl(hue,200,peak_lum,peak_alp),1.5))
            p.drawLine(int(x),int(pky),int(x+bw),int(pky))
        p.end()


class WaveBar(QWidget):
    seeked=pyqtSignal(float)
    def __init__(self,parent=None):
        super().__init__(parent); self._prog=0.0; self._hov=-1.0; self._drag=False
        self._is_dark = True; self._accent = "#20B2AA"
        self.setFixedHeight(50); self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self._shape=[random.uniform(.08,.92) for _ in range(200)]
    def set_theme(self, is_dark: bool, accent: str = "#20B2AA"):
        self._is_dark = is_dark; self._accent = accent; self.update()
    def set_progress(self,f): self._prog=max(0.,min(1.,f)); self.update()
    def set_shape(self,s): self._shape=s; self.update()
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self._drag=True; self._prog=max(0.,min(1.,e.position().x()/self.width())); self.update()
    def mouseMoveEvent(self,e):
        self._hov=e.position().x()/self.width()
        if self._drag: self._prog=max(0.,min(1.,self._hov)); self.update()
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton and self._drag:
            self._drag=False; self.seeked.emit(self._prog)
    def leaveEvent(self,e): self._hov=-1.; self.update()
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height(); mid=h//2
        bg = QColor("#0D1117") if self._is_dark else QColor("#F8FAFC")
        p.fillRect(0,0,w,h,bg)
        ac = QColor(self._accent)
        n=len(self._shape); cx=int(self._prog*w)
        for xi in range(w):
            amp=self._shape[int(xi/w*n)]*(mid-4)
            if xi<cx:
                clr=QColor(ac.red(),ac.green(),ac.blue(),170)
            else:
                a = 40 if self._is_dark else 60
                clr=QColor(ac.red(),ac.green(),ac.blue(),a)
            p.setPen(QPen(clr,1)); p.drawLine(xi,int(mid-amp),xi,int(mid+amp))
        p.setPen(QPen(ac,2)); p.drawLine(cx,3,cx,h-3)
        if 0<=self._hov<=1.:
            hx=int(self._hov*w)
            hint_col = QColor(255,255,255,18) if self._is_dark else QColor(0,0,0,15)
            p.setPen(QPen(hint_col,1)); p.drawLine(hx,0,hx,h)
        p.end()

# ---------------------------------------------------------------------------
# Mini Player — compact floating always-on-top window
# ---------------------------------------------------------------------------
class MiniArt(QWidget):
    """40×40 rounded-square album art thumbnail for the mini player."""
    def __init__(self, theme: dict, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 40)
        self._px: Optional[QPixmap] = None
        self._theme = theme

    def set_art(self, px: Optional[QPixmap]):
        self._px = px
        self.update()

    def set_theme(self, theme: dict):
        self._theme = theme
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self._theme
        r = self.rect()
        path = QPainterPath()
        path.addRoundedRect(0, 0, r.width(), r.height(), 8, 8)
        p.setClipPath(path)
        if self._px and not self._px.isNull():
            sc = self._px.scaled(r.width(), r.height(),
                                 Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                 Qt.TransformationMode.SmoothTransformation)
            ox = (sc.width()  - r.width())  // 2
            oy = (sc.height() - r.height()) // 2
            p.drawPixmap(-ox, -oy, sc)
        else:
            p.fillPath(path, QBrush(QColor(t['accent_dim'])))
            px2 = _icon_pixmap("music", 18, t['accent'])
            p.drawPixmap(r.width()//2 - 9, r.height()//2 - 9, px2)
        p.setClipping(False)
        p.setPen(QPen(QColor(t['border_focus']), 1))
        p.drawPath(path)
        p.end()


class MiniPlayer(QWidget):
    """Compact always-on-top playback bar. Signals route back to MainWindow."""
    sig_play   = pyqtSignal()
    sig_prev   = pyqtSignal()
    sig_next   = pyqtSignal()
    sig_stop   = pyqtSignal()
    sig_close  = pyqtSignal()
    sig_vol    = pyqtSignal(int)
    sig_seek   = pyqtSignal(float)
    sig_shuf   = pyqtSignal(bool)
    sig_rep    = pyqtSignal(bool)

    def __init__(self, theme: dict, parent=None):
        super().__init__(parent,
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.FramelessWindowHint  |
            Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(500, 110)
        self._theme = theme
        self._drag_pos = None
        self._shuffled = False
        self._repeated = False
        self._art_px: Optional[QPixmap] = None
        self._build()

    # ── Drag to move ──────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
    def mouseMoveEvent(self, e):
        if self._drag_pos and e.buttons() == Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)
    def mouseReleaseEvent(self, e):
        self._drag_pos = None

    # ── Build / rebuild (called on init and on every theme change) ─────
    def _build(self):
        t = self._theme

        # Clear existing layout
        if self.layout():
            while self.layout().count():
                child = self.layout().takeAt(0)
                if child.widget():
                    child.widget().deleteLater()
            QWidget().setLayout(self.layout())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # ── Card shell ────────────────────────────────────────────────
        self._card = QWidget()
        self._card.setObjectName("miniCard")
        self._card.setStyleSheet(f"""
            #miniCard {{
                background: {t['bg_card']};
                border: 1px solid {t['border_focus']};
                border-radius: 16px;
            }}
        """)
        cl = QVBoxLayout(self._card)
        cl.setContentsMargins(10, 10, 12, 8)
        cl.setSpacing(5)

        # ── Row 1: art · info · time ──────────────────────────────────
        row1 = QHBoxLayout(); row1.setSpacing(10)

        self._mini_art = MiniArt(t)
        self._mini_art.set_art(self._art_px)

        info_col = QVBoxLayout(); info_col.setSpacing(1)
        self.lbl_mini_title = QLabel("No track")
        self.lbl_mini_title.setStyleSheet(
            f"font-size:12px;font-weight:600;color:{t['text_primary']};background:transparent;")
        self.lbl_mini_title.setMaximumWidth(220)
        self.lbl_mini_title.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_mini_artist = QLabel("")
        self.lbl_mini_artist.setStyleSheet(
            f"font-size:10px;color:{t['text_secondary']};background:transparent;")
        self.lbl_mini_artist.setMaximumWidth(220)
        info_col.addWidget(self.lbl_mini_title)
        info_col.addWidget(self.lbl_mini_artist)

        self.lbl_mp_pos = QLabel("0:00")
        self.lbl_mp_pos.setStyleSheet(
            f"font-size:9px;font-family:Consolas,monospace;color:{t['text_muted']};background:transparent;")
        self.lbl_mp_dur = QLabel("0:00")
        self.lbl_mp_dur.setStyleSheet(
            f"font-size:9px;font-family:Consolas,monospace;color:{t['text_muted']};background:transparent;")

        row1.addWidget(self._mini_art)
        row1.addLayout(info_col)
        row1.addStretch()
        row1.addWidget(self.lbl_mp_pos)
        row1.addWidget(self.lbl_mp_dur)
        cl.addLayout(row1)

        # ── Row 2: seekable progress bar ──────────────────────────────
        self.seek_mini = QSlider(Qt.Orientation.Horizontal)
        self.seek_mini.setRange(0, 1000)
        self.seek_mini.setValue(0)
        self.seek_mini.setFixedHeight(14)
        self.seek_mini.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 3px; background: {t['border']}; border-radius: 1px;
            }}
            QSlider::sub-page:horizontal {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {t['accent_dim']}, stop:1 {t['accent']});
                border-radius: 1px;
            }}
            QSlider::handle:horizontal {{
                width: 10px; height: 10px;
                background: {t['accent_hover']};
                border-radius: 5px; margin: -4px 0;
                border: 2px solid {t['bg_card']};
            }}
            QSlider::handle:horizontal:hover {{ background: {t['accent']}; }}
        """)
        self.seek_mini.sliderReleased.connect(
            lambda: self.sig_seek.emit(self.seek_mini.value() / 1000.0))
        cl.addWidget(self.seek_mini)

        # ── Row 3: transport controls ─────────────────────────────────
        ctrl_row = QHBoxLayout(); ctrl_row.setSpacing(3)

        def _mk(icon, size=14, tip="", checkable=False):
            b = QPushButton()
            b.setFixedSize(28, 28)
            b.setCheckable(checkable)
            b.setIcon(_btn_icon(icon, size, t["text_secondary"]))
            b.setIconSize(QSize(size, size))
            b.setToolTip(tip)
            b.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; border: none; border-radius: 6px;
                }}
                QPushButton:hover {{
                    background: {t['accent_muted']};
                    border: 1px solid {t['accent_dim']};
                }}
                QPushButton:checked {{
                    background: {t['accent_muted']};
                    border: 1px solid {t['accent']};
                }}
            """)
            return b

        self.btn_mp_shuf = _mk("shuffle", 14, "Shuffle",  checkable=True)
        self.btn_mp_prev = _mk("prev",    14, "Previous")
        self.btn_mp_play = _mk("play",    16, "Play / Pause")
        self.btn_mp_next = _mk("next",    14, "Next")
        self.btn_mp_stop = _mk("stop",    14, "Stop")
        self.btn_mp_rep  = _mk("repeat",  14, "Repeat",   checkable=True)

        self.vol_mini = QSlider(Qt.Orientation.Horizontal)
        self.vol_mini.setRange(0, 100); self.vol_mini.setValue(80)
        self.vol_mini.setFixedWidth(60)
        self.vol_mini.setFixedHeight(14)
        self.vol_mini.setStyleSheet(f"""
            QSlider::groove:horizontal {{height:3px;background:{t['border']};border-radius:1px;}}
            QSlider::sub-page:horizontal {{background:{t['accent']};border-radius:1px;}}
            QSlider::handle:horizontal {{
                width:10px;height:10px;background:{t['accent_hover']};
                border-radius:5px;margin:-4px 0;border:2px solid {t['bg_card']};
            }}
        """)
        self.vol_mini.valueChanged.connect(self.sig_vol)

        self.btn_mp_expand = QPushButton("⤢")
        self.btn_mp_expand.setFixedSize(28, 28)
        self.btn_mp_expand.setToolTip("Restore full Aurora window  (Ctrl+M)")
        self.btn_mp_expand.setStyleSheet(f"""
            QPushButton {{
                background: {t['accent_muted']};
                border: 1px solid {t['accent_dim']};
                border-radius: 6px;
                color: {t['accent_hover']};
                font-size: 13px; font-weight: 600;
            }}
            QPushButton:hover {{
                background: {t['accent_dim']};
                border-color: {t['accent']};
            }}
        """)

        ctrl_row.addWidget(self.btn_mp_shuf)
        ctrl_row.addWidget(self.btn_mp_prev)
        ctrl_row.addWidget(self.btn_mp_play)
        ctrl_row.addWidget(self.btn_mp_next)
        ctrl_row.addWidget(self.btn_mp_stop)
        ctrl_row.addWidget(self.btn_mp_rep)
        ctrl_row.addStretch()
        ctrl_row.addWidget(_icon_pixmap_label("volume", 12, t["text_muted"]))
        ctrl_row.addWidget(self.vol_mini)
        ctrl_row.addSpacing(4)
        ctrl_row.addWidget(self.btn_mp_expand)
        cl.addLayout(ctrl_row)

        outer.addWidget(self._card)

        # ── Wire signals ──────────────────────────────────────────────
        self.btn_mp_prev.clicked.connect(self.sig_prev)
        self.btn_mp_play.clicked.connect(self.sig_play)
        self.btn_mp_next.clicked.connect(self.sig_next)
        self.btn_mp_stop.clicked.connect(self.sig_stop)
        self.btn_mp_expand.clicked.connect(self.sig_close)
        self.btn_mp_shuf.toggled.connect(self.sig_shuf)
        self.btn_mp_rep.toggled.connect(self.sig_rep)

        # Restore toggle states after rebuild
        self.btn_mp_shuf.setChecked(self._shuffled)
        self.btn_mp_rep.setChecked(self._repeated)

    # ── Public API ────────────────────────────────────────────────────
    def set_art(self, px: Optional[QPixmap]):
        self._art_px = px
        self._mini_art.set_art(px)

    def update_track(self, title: str, artist: str):
        self.lbl_mini_title.setText(title[:32] + "…" if len(title) > 32 else title)
        self.lbl_mini_artist.setText(artist[:32] + "…" if len(artist) > 32 else artist)

    def set_playing(self, playing: bool):
        icon = "pause" if playing else "play"
        self.btn_mp_play.setIcon(_btn_icon(icon, 16, self._theme["text_secondary"]))
        self.btn_mp_play.setIconSize(QSize(16, 16))

    def set_progress(self, frac: float, pos_str: str = "", dur_str: str = ""):
        frac = max(0.0, min(1.0, frac))
        if not self.seek_mini.isSliderDown():
            self.seek_mini.blockSignals(True)
            self.seek_mini.setValue(int(frac * 1000))
            self.seek_mini.blockSignals(False)
        if pos_str:
            self.lbl_mp_pos.setText(pos_str)
        if dur_str:
            self.lbl_mp_dur.setText(dur_str)

    def set_volume(self, v: int):
        self.vol_mini.blockSignals(True)
        self.vol_mini.setValue(v)
        self.vol_mini.blockSignals(False)

    def set_shuffle(self, v: bool):
        self._shuffled = v
        self.btn_mp_shuf.blockSignals(True)
        self.btn_mp_shuf.setChecked(v)
        self.btn_mp_shuf.blockSignals(False)

    def set_repeat(self, v: bool):
        self._repeated = v
        self.btn_mp_rep.blockSignals(True)
        self.btn_mp_rep.setChecked(v)
        self.btn_mp_rep.blockSignals(False)

    def apply_theme(self, theme: dict):
        """Live hot-swap: rebuild UI with the new theme colours."""
        self._theme = theme
        self._build()

    def closeEvent(self, event):
        event.ignore()
        self.sig_close.emit()


def _icon_pixmap_label(name: str, size: int, color: str) -> QLabel:
    """Return a QLabel containing a painted icon — used inline in layouts."""
    lbl = QLabel()
    lbl.setPixmap(_icon_pixmap(name, size, color))
    lbl.setFixedSize(size, size)
    lbl.setStyleSheet("background:transparent;")
    return lbl


# ---------------------------------------------------------------------------
# Scan worker
# ---------------------------------------------------------------------------
class ScanWorker(QObject):
    found=pyqtSignal(str); progress=pyqtSignal(int,int); done=pyqtSignal(int)
    def __init__(self,folders):
        super().__init__(); self._f=folders; self._cancel=False
    def cancel(self): self._cancel=True
    def run(self):
        files=[]
        for folder in self._f:
            root=Path(folder)
            if root.is_dir():
                for pf in root.rglob("*"):
                    if pf.is_file() and pf.suffix.lower() in SUPPORTED: files.append(pf)
        total=len(files)
        for i,pf in enumerate(files):
            if self._cancel: break
            self.found.emit(str(pf)); self.progress.emit(i+1,total)
        self.done.emit(total)

# ---------------------------------------------------------------------------
# Radio Station data
# ---------------------------------------------------------------------------
BUILTIN_STATIONS = [
    {"name":"BBC Radio 1",          "url":"https://stream.live.vc.bbcmedia.co.uk/bbc_radio_one",    "genre":"Pop / Dance"},
    {"name":"BBC Radio 6 Music",    "url":"https://stream.live.vc.bbcmedia.co.uk/bbc_6music",       "genre":"Alternative"},
    {"name":"BBC World Service",    "url":"https://stream.live.vc.bbcmedia.co.uk/bbc_world_service","genre":"News / Talk"},
    {"name":"KEXP 90.3 FM",         "url":"https://kexp-mp3-128.streamguys1.com/kexp128.mp3",        "genre":"Indie"},
    {"name":"SomaFM Groove Salad",  "url":"https://ice1.somafm.com/groovesalad-128-mp3",             "genre":"Ambient / Chill"},
    {"name":"SomaFM Deep Space One","url":"https://ice1.somafm.com/deepspaceone-128-mp3",            "genre":"Ambient / Electronic"},
    {"name":"SomaFM Indie Pop Rocks","url":"https://ice1.somafm.com/indiepop-128-mp3",              "genre":"Indie Pop"},
    {"name":"FIP Radio",            "url":"https://icecast.radiofrance.fr/fip-midfi.mp3",            "genre":"Eclectic"},
    {"name":"Jazz FM",              "url":"https://listen.jazzfm.com/jazzfm_128.mp3",               "genre":"Jazz"},
    {"name":"WQXR Classical",       "url":"https://stream.wqxr.org/wqxr",                           "genre":"Classical"},
    {"name":"NPR News",             "url":"https://npr-ice.streamguys1.com/live.mp3",               "genre":"News / Talk"},
    {"name":"Absolute Radio",       "url":"https://icy-e-bab-04-cr.sharp-stream.com/absoluteradio.mp3","genre":"Rock"},
    {"name":"Radio Paradise",       "url":"https://stream.radioparadise.com/mp3-128",               "genre":"Rock / World"},
    {"name":"Smooth Jazz 24/7",     "url":"https://smoothjazz.cdnstream1.com/2585_128.mp3",         "genre":"Smooth Jazz"},
    {"name":"1.FM Country",         "url":"https://strm112.1.fm/uscountry_mobile_mp3",              "genre":"Country"},
    {"name":"Lofi Hip Hop",         "url":"https://lofi.stream.laut.fm/lofi",                       "genre":"Lofi / Hip-Hop"},
    {"name":"1.FM Metal Zone",      "url":"https://strm112.1.fm/themetalzone_mobile_mp3",            "genre":"Metal"},
    {"name":"DI.fm Chillout",       "url":"https://prem2.di.fm/chillout?listen_key=public",         "genre":"Chillout / Electronic"},
    {"name":"1.FM Salsa",           "url":"https://strm112.1.fm/salsa_mobile_mp3",                  "genre":"Latin / Salsa"},
]

# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):

    def __init__(self, engine: AudioEngine, library: LibraryManager,
                 settings: Settings, parent=None):
        super().__init__(parent)
        self._engine=engine; self._library=library; self._settings=settings
        self._tracks: list[Track]=[]
        self._current_idx=-1; self._shuffle=False; self._repeat=False
        self._liked: set[str]=set()
        self._eq_sliders: dict[str,QSlider]={}; self._eq_labels: dict[str,QLabel]={}
        self._eq_state=EqualizerState.from_dict(settings.equalizer)
        self._scan_thread: Optional[QThread]=None; self._scanner: Optional[ScanWorker]=None
        self._playlists: dict[str,list[str]]={}   # name -> list of path strings
        self._radio_stations=list(BUILTIN_STATIONS)
        self._custom_stations=[]
        self._play_counts: dict[str,int]={}
        self._is_radio=False; self._radio_name=""
        self._advancing=False          # guard: prevent double auto-advance
        self._podcasts: dict={}        # podcast subscriptions
        self._pl_tag_cache: dict[str,str]={}   # path_str -> display label cache
        self._mini_player: Optional[MiniPlayer] = None   # lazy-created

        # ── Performance: debounce search & throttle lib refresh ────────
        self._lib_search_timer = QTimer(self)
        self._lib_search_timer.setSingleShot(True)
        self._lib_search_timer.setInterval(180)   # 180 ms debounce
        self._lib_search_timer.timeout.connect(self._lib_search_execute)
        self._lib_search_pending = ""
        self._lib_table_dirty = False   # flag: rebuild table on next visit

        self._is_dark = True
        self._theme = DARK_THEME
        self.setWindowTitle("Aurora"); self.setMinimumSize(1060,700)
        self.resize(1340,860)

        self._build_ui(); self._apply_theme(); self._connect(); self._shortcuts(); self._tray()
        self._pos_timer=QTimer(self); self._pos_timer.setInterval(300)   # 300 ms — smooth enough, lighter
        self._pos_timer.timeout.connect(self._update_pos); self._pos_timer.start()
        self._load_user_data()
        log.info("MainWindow ready")


    # ==========================================================================
    # THEME
    # ==========================================================================
    def _apply_theme(self):
        self._theme = DARK_THEME if self._is_dark else LIGHT_THEME
        self.setStyleSheet(_build_stylesheet(self._theme))
        if hasattr(self, "btn_theme"):
            ico = "sun" if self._is_dark else "moon"
            self.btn_theme.setIcon(_btn_icon(ico, 16, self._theme["text_secondary"]))
        # Propagate to custom-painted widgets
        if hasattr(self, "art"):
            accent = self._theme["accent"]
            self.art.set_theme(self._is_dark)
            self.spectrum.set_theme(self._is_dark)
            self.wavebar.set_theme(self._is_dark, accent)
        # Update mini player theme if it exists
        if self._mini_player:
            self._mini_player.apply_theme(self._theme)
        # Theme-sensitive inline-styled labels
        if hasattr(self, "lbl_np_live"):
            muted = self._theme["text_muted"]
            self.lbl_np_live.setStyleSheet(
                f"font-size:9px;color:{muted};letter-spacing:2px;"
                "font-family:Consolas,monospace;background:transparent;")
        if hasattr(self, "lbl_el"):
            sec = self._theme["text_label"]
            ts = f"font-family:Consolas;font-size:11px;color:{sec};padding:0 2px;"
            self.lbl_el.setStyleSheet(ts); self.lbl_tot.setStyleSheet(ts)
        # Update stat card value colours to follow theme
        if hasattr(self, "st_tracks"):
            pairs = [("st_tracks","stat_tracks"),("st_dur","stat_dur"),
                     ("st_fmt","stat_fmt"),("st_plays","stat_plays")]
            for attr, key in pairs:
                lbl = getattr(self, attr, None)
                if lbl:
                    lbl.setStyleSheet(
                        f"font-size:16px;font-weight:700;color:{self._theme[key]};")

    def _toggle_theme(self):
        self._is_dark = not self._is_dark
        self._apply_theme()
        if hasattr(self, "set_theme_combo"):
            self.set_theme_combo.blockSignals(True)
            self.set_theme_combo.setCurrentText("Dark" if self._is_dark else "Light")
            self.set_theme_combo.blockSignals(False)
        self._save_user_data()   # persist immediately so splash reads correct theme next launch

    # ==========================================================================
    # BUILD UI
    # ==========================================================================
    def _build_ui(self):
        root=QWidget(); self.setCentralWidget(root)
        rl=QHBoxLayout(root); rl.setContentsMargins(0,0,0,0); rl.setSpacing(0)
        rl.addWidget(self._sidebar()); rl.addWidget(self._main_area(),stretch=1)
        self._sb=QStatusBar(); self.setStatusBar(self._sb)
        self._sb.showMessage("Ready  |  Add files or a folder to begin")

    # ---- Sidebar ----
    def _sidebar(self):
        sb=QWidget(); sb.setObjectName("sidebar"); sb.setFixedWidth(236)
        sv=QVBoxLayout(sb); sv.setContentsMargins(0,0,0,0); sv.setSpacing(0)

        # Logo
        lb=QWidget(); lb.setObjectName("logoBox"); lb.setFixedHeight(60)
        ll=QHBoxLayout(lb); ll.setContentsMargins(18,0,18,0)
        lc=QVBoxLayout(); lc.setSpacing(1)
        lt=QLabel("Aurora"); lt.setObjectName("logoText")
        ls=QLabel("AUDIO PLAYER"); ls.setObjectName("logoBadge")
        lc.addWidget(lt); lc.addWidget(ls); ll.addLayout(lc); ll.addStretch()
        self.btn_theme = QPushButton(); self.btn_theme.setObjectName("ctrlBtn")
        self.btn_theme.setFixedSize(32, 32); self.btn_theme.setToolTip("Toggle Dark / Light mode")
        self.btn_theme.setIcon(_btn_icon("sun", 16, "#20B2AA")); self.btn_theme.setIconSize(QSize(16,16))
        self.btn_theme.clicked.connect(self._toggle_theme)
        ll.addWidget(self.btn_theme)
        sv.addWidget(lb)

        # Nav
        self._nav_btns=[]
        nav=[("play","Now Playing","np"),("music","Library","lib"),
             ("playlist","Playlists","pl"),("radio","Radio","radio"),
             ("podcast","Podcasts","pod"),("eq","Equalizer","eq"),
             ("settings","Settings","set"),("about","About","about")]
        for icon,label,pid in nav:
            btn=QPushButton("  "+label); btn.setObjectName("navBtn")
            btn.setCheckable(True); btn.setChecked(pid=="np")
            btn.setFixedHeight(44); btn.setProperty("pid",pid)
            btn.setIcon(_btn_icon(icon,16,"#475569")); btn.setIconSize(QSize(16,16))
            btn.clicked.connect(self._nav_click)
            sv.addWidget(btn); self._nav_btns.append(btn)

        sv.addSpacing(4)
        ql=QLabel("QUEUE"); ql.setObjectName("qLabel"); sv.addWidget(ql)

        br=QHBoxLayout(); br.setContentsMargins(8,0,8,6); br.setSpacing(4)
        self.btn_addF=QPushButton("Files"); self.btn_addF.setObjectName("miniBtn")
        self.btn_addD=QPushButton("Folder"); self.btn_addD.setObjectName("miniBtn")
        self.btn_clr=QPushButton("Clear"); self.btn_clr.setObjectName("miniBtn")
        self.btn_addF.setIcon(_btn_icon("plus",12,"#20B2AA")); self.btn_addF.setIconSize(QSize(12,12))
        self.btn_addD.setIcon(_btn_icon("folder",12,"#20B2AA")); self.btn_addD.setIconSize(QSize(12,12))
        self.btn_clr.setIcon(_btn_icon("delete",12,"#20B2AA")); self.btn_clr.setIconSize(QSize(12,12))
        for b in (self.btn_addF,self.btn_addD,self.btn_clr): br.addWidget(b)
        sv.addLayout(br)

        self.scan_bar=QProgressBar(); self.scan_bar.setVisible(False)
        self.scan_bar.setTextVisible(False); sv.addWidget(self.scan_bar)

        self.q_list=QListWidget(); self.q_list.setObjectName("playlist")
        self.q_list.setSpacing(1)
        self.q_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sv.addWidget(self.q_list)

        strip=QWidget(); strip.setObjectName("statBar"); strip.setFixedHeight(30)
        sl=QHBoxLayout(strip); sl.setContentsMargins(0,0,0,0)
        self.lbl_cnt=QLabel("0 tracks"); self.lbl_cnt.setObjectName("statTxt")
        self.lbl_qt=QLabel(""); self.lbl_qt.setObjectName("statTxt")
        sl.addWidget(self.lbl_cnt); sl.addStretch(); sl.addWidget(self.lbl_qt)
        sv.addWidget(strip)
        return sb

    # ---- Main area ----
    def _main_area(self):
        w=QWidget(); wv=QVBoxLayout(w); wv.setContentsMargins(0,0,0,0); wv.setSpacing(0)

        tb=QWidget(); tb.setObjectName("topBar")
        tl=QHBoxLayout(tb); tl.setContentsMargins(28,0,22,0)
        self.lbl_page=QLabel("Now Playing"); self.lbl_page.setObjectName("pageTitle")

        # Mini player toggle button — visible text label so it's discoverable
        self.btn_mini = QPushButton("  Mini Player")
        self.btn_mini.setObjectName("actBtn")
        self.btn_mini.setFixedHeight(28)
        self.btn_mini.setToolTip("Switch to Mini Player  (Ctrl+M)")
        self.btn_mini.setIcon(_btn_icon("music", 13, "#20B2AA"))
        self.btn_mini.setIconSize(QSize(13, 13))
        self.btn_mini.clicked.connect(self._show_mini_player)

        tl.addWidget(self.lbl_page); tl.addStretch()
        tl.addWidget(self.btn_mini)
        wv.addWidget(tb)

        self._stack=QStackedWidget()
        self._stack.addWidget(self._page_np())        # 0
        self._stack.addWidget(self._page_library())   # 1
        self._stack.addWidget(self._page_playlists()) # 2
        self._stack.addWidget(self._page_radio())     # 3
        self._stack.addWidget(self._page_podcasts())  # 4
        self._stack.addWidget(self._page_eq())        # 5
        self._stack.addWidget(self._page_settings())  # 6
        self._stack.addWidget(self._page_about())     # 7
        wv.addWidget(self._stack)
        return w

    # ---- Now Playing page ----
    def _page_np(self):
        page=QWidget()
        sc=QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        c=QWidget(); cv=QVBoxLayout(c); cv.setContentsMargins(28,22,28,22); cv.setSpacing(16)

        # Now playing card
        np=QWidget(); np.setObjectName("card")
        nl=QHBoxLayout(np); nl.setSpacing(20)
        self.art=AlbumArt(size=124); nl.addWidget(self.art)

        nfo=QVBoxLayout(); nfo.setSpacing(5)
        brow=QHBoxLayout(); brow.setSpacing(8)
        self.lbl_np_live=QLabel("NOW PLAYING"); self.lbl_np_live.setObjectName("secLabel")
        self.lbl_fmt=QLabel("—"); self.lbl_fmt.setObjectName("fmtTag")
        brow.addWidget(self.lbl_np_live); brow.addWidget(self.lbl_fmt); brow.addStretch()
        nfo.addLayout(brow)
        self.lbl_title=QLabel("No track loaded"); self.lbl_title.setObjectName("npTitle")
        self.lbl_title.setWordWrap(True)
        self.lbl_artist=QLabel("Add files or a folder to begin"); self.lbl_artist.setObjectName("npArtist")
        self.lbl_album=QLabel(""); self.lbl_album.setObjectName("npAlbum")
        nfo.addWidget(self.lbl_title); nfo.addWidget(self.lbl_artist); nfo.addWidget(self.lbl_album)
        nfo.addSpacing(8)
        ar=QHBoxLayout(); ar.setSpacing(6)
        self.btn_like=QPushButton("Like"); self.btn_like.setObjectName("actBtn")
        self.btn_like.setIcon(_btn_icon("heart",14,"#20B2AA")); self.btn_like.setIconSize(QSize(14,14))
        self.btn_addpl=QPushButton("Add to Playlist"); self.btn_addpl.setObjectName("actBtn")
        self.btn_addpl.setIcon(_btn_icon("plus",13,"#20B2AA")); self.btn_addpl.setIconSize(QSize(13,13))
        self.btn_info=QPushButton("Info"); self.btn_info.setObjectName("actBtn")
        self.btn_info.setIcon(_btn_icon("info",14,"#20B2AA")); self.btn_info.setIconSize(QSize(14,14))
        for b in (self.btn_like,self.btn_addpl,self.btn_info): ar.addWidget(b)
        ar.addStretch(); nfo.addLayout(ar)
        self.lbl_loading = QLabel(""); self.lbl_loading.setStyleSheet("font-size:10px;color:#20B2AA;font-family:Consolas;background:transparent;padding:0;")
        nfo.addWidget(self.lbl_loading)
        nl.addLayout(nfo); nl.addStretch()
        sc2=QVBoxLayout(); sc2.setSpacing(0)
        self.spectrum=Spectrum(bars=42); self.spectrum.setFixedWidth(195)
        sc2.addWidget(self.spectrum); sc2.addStretch(); nl.addLayout(sc2)
        cv.addWidget(np)

        # Controls card
        cc=QWidget(); cc.setObjectName("card"); cl=QVBoxLayout(cc); cl.setSpacing(12)
        self.wavebar=WaveBar(); cl.addWidget(self.wavebar)
        tr=QHBoxLayout()
        self.lbl_el=QLabel("0:00"); self.lbl_el.setStyleSheet("font-family:Consolas;font-size:11px;color:#475569;padding:0 2px;")
        self.lbl_tot=QLabel("0:00"); self.lbl_tot.setStyleSheet("font-family:Consolas;font-size:11px;color:#475569;padding:0 2px;")
        tr.addWidget(self.lbl_el); tr.addStretch(); tr.addWidget(self.lbl_tot)
        cl.addLayout(tr)

        ctr=QHBoxLayout(); ctr.setSpacing(8)
        self.btn_shuf=QPushButton(); self.btn_shuf.setObjectName("ctrlBtn"); self.btn_shuf.setCheckable(True)
        self.btn_shuf.setIcon(_btn_icon("shuffle",18,"#20B2AA")); self.btn_shuf.setIconSize(QSize(18,18))
        self.btn_shuf.setToolTip("Shuffle")
        self.btn_prev=QPushButton(); self.btn_prev.setObjectName("ctrlBtn")
        self.btn_prev.setIcon(_btn_icon("prev",18,"#94A3B8")); self.btn_prev.setIconSize(QSize(18,18))
        self.btn_prev.setToolTip("Previous")
        self.btn_play=QPushButton(); self.btn_play.setObjectName("playBtn")
        self.btn_play.setIcon(_btn_icon("play",22,"#ffffff")); self.btn_play.setIconSize(QSize(22,22))
        self.btn_play.setToolTip("Play / Pause")
        self.btn_next=QPushButton(); self.btn_next.setObjectName("ctrlBtn")
        self.btn_next.setIcon(_btn_icon("next",18,"#94A3B8")); self.btn_next.setIconSize(QSize(18,18))
        self.btn_next.setToolTip("Next")
        self.btn_rep=QPushButton(); self.btn_rep.setObjectName("ctrlBtn"); self.btn_rep.setCheckable(True)
        self.btn_rep.setIcon(_btn_icon("repeat",18,"#20B2AA")); self.btn_rep.setIconSize(QSize(18,18))
        self.btn_rep.setToolTip("Repeat")
        self.btn_stop=QPushButton(); self.btn_stop.setObjectName("ctrlBtn")
        self.btn_stop.setIcon(_btn_icon("stop",16,"#94A3B8")); self.btn_stop.setIconSize(QSize(16,16))
        self.btn_stop.setToolTip("Stop")
        ctr.addWidget(self.btn_shuf); ctr.addStretch()
        ctr.addWidget(self.btn_prev); ctr.addSpacing(4)
        ctr.addWidget(self.btn_play); ctr.addSpacing(4)
        ctr.addWidget(self.btn_next); ctr.addWidget(self.btn_stop); ctr.addStretch()
        ctr.addWidget(self.btn_rep); cl.addLayout(ctr)

        ex=QHBoxLayout(); ex.setSpacing(14)
        for lbl,slattr,vlattr,lo,hi,val,w2,unit in [
            ("Crossfade","cf_sl","cf_vl",0,12,3,80,"s"),
            ("Volume","vol_sl","vol_vl",0,100,80,110,"%"),
        ]:
            lb=QLabel(lbl); lb.setStyleSheet("font-size:11px;color:#475569;padding:0 4px 0 0;")
            sl=QSlider(Qt.Orientation.Horizontal); sl.setRange(lo,hi); sl.setValue(val); sl.setFixedWidth(w2)
            vl=QLabel(f"{val}{unit}"); vl.setStyleSheet("font-family:Consolas;font-size:11px;color:#475569;min-width:32px;padding:0 0 0 4px;")
            setattr(self,slattr,sl); setattr(self,vlattr,vl)
            ex.addWidget(lb); ex.addWidget(sl); ex.addWidget(vl)
            if lbl=="Crossfade": ex.addStretch()
        cl.addLayout(ex)
        cv.addWidget(cc)

        # Stats row
        sr=QHBoxLayout(); sr.setSpacing(10)
        for title,attr,color in [("Tracks","st_tracks","#20B2AA"),("Duration","st_dur","#38BDF8"),("Formats","st_fmt","#34D399"),("Plays","st_plays","#F59E0B")]:
            sc3=QWidget(); sc3.setObjectName("card")
            scl=QVBoxLayout(sc3); scl.setContentsMargins(12,10,12,10); scl.setSpacing(2)
            t=QLabel(title.upper()); t.setObjectName("secLabel")
            v=QLabel("—"); v.setStyleSheet(f"font-size:16px;font-weight:700;color:{color};background:transparent;")
            setattr(self,attr,v); scl.addWidget(t); scl.addWidget(v); sr.addWidget(sc3)
        cv.addLayout(sr)
        cv.addStretch()
        sc.setWidget(c)
        pl=QVBoxLayout(page); pl.setContentsMargins(0,0,0,0); pl.addWidget(sc)
        return page

    # ---- Library page ----
    def _page_library(self):
        page=QWidget(); pv=QVBoxLayout(page); pv.setContentsMargins(28,22,28,22); pv.setSpacing(14)
        # Search bar
        sr=QHBoxLayout(); sr.setSpacing(8)
        self.lib_search=QLineEdit(); self.lib_search.setPlaceholderText("Search library by title, artist or album...")
        self.lib_search.setMinimumHeight(36)
        self.btn_lib_scan=QPushButton("Scan Folder"); self.btn_lib_scan.setObjectName("actBtn")
        self.btn_lib_scan.setIcon(_btn_icon("folder",14,"#20B2AA")); self.btn_lib_scan.setIconSize(QSize(14,14))
        sr.addWidget(self.lib_search,stretch=1); sr.addWidget(self.btn_lib_scan); pv.addLayout(sr)
        # Table
        self.lib_table=QTableWidget(0,5)
        self.lib_table.setHorizontalHeaderLabels(["Title","Artist","Album","Duration","Format"])
        self.lib_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.lib_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents)
        self.lib_table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.ResizeToContents)
        self.lib_table.horizontalHeader().setSectionResizeMode(3,QHeaderView.ResizeMode.Fixed); self.lib_table.setColumnWidth(3,60)
        self.lib_table.horizontalHeader().setSectionResizeMode(4,QHeaderView.ResizeMode.Fixed); self.lib_table.setColumnWidth(4,58)
        self.lib_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.lib_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.lib_table.setAlternatingRowColors(False)
        self.lib_table.verticalHeader().setDefaultSectionSize(34)
        self.lib_table.verticalHeader().setVisible(False)
        self.lib_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pv.addWidget(self.lib_table)
        br=QHBoxLayout(); br.setSpacing(8)
        self.btn_lib_play=QPushButton("Play Selected"); self.btn_lib_play.setObjectName("actBtn")
        self.btn_lib_play.setIcon(_btn_icon("play",13,"#20B2AA")); self.btn_lib_play.setIconSize(QSize(13,13))
        self.btn_lib_add=QPushButton("Add to Queue"); self.btn_lib_add.setObjectName("actBtn")
        self.btn_lib_add.setIcon(_btn_icon("plus",13,"#20B2AA")); self.btn_lib_add.setIconSize(QSize(13,13))
        self.lbl_lib_count=QLabel(""); self.lbl_lib_count.setStyleSheet("font-size:11px;color:#475569;font-family:Consolas;padding-left:6px;")
        br.addWidget(self.btn_lib_play); br.addWidget(self.btn_lib_add); br.addStretch(); br.addWidget(self.lbl_lib_count)
        pv.addLayout(br)
        return page

    # ---- Playlists page ----
    def _page_playlists(self):
        page=QWidget(); pv=QHBoxLayout(page); pv.setContentsMargins(28,22,28,22); pv.setSpacing(16)
        # Left: playlist list
        lc=QVBoxLayout(); lc.setSpacing(8)
        lt=QLabel("MY PLAYLISTS"); lt.setObjectName("secLabel")
        lc.addWidget(lt)
        self.pl_list=QListWidget(); self.pl_list.setObjectName("playlist")
        self.pl_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pl_list.setMaximumWidth(200); lc.addWidget(self.pl_list)
        pbr=QHBoxLayout(); pbr.setSpacing(6)
        self.btn_pl_new=QPushButton("New"); self.btn_pl_new.setObjectName("miniBtn")
        self.btn_pl_new.setIcon(_btn_icon("plus",12,"#20B2AA")); self.btn_pl_new.setIconSize(QSize(12,12))
        self.btn_pl_del=QPushButton("Delete"); self.btn_pl_del.setObjectName("miniBtn")
        self.btn_pl_del.setIcon(_btn_icon("delete",12,"#20B2AA")); self.btn_pl_del.setIconSize(QSize(12,12))
        self.btn_pl_rename=QPushButton("Rename"); self.btn_pl_rename.setObjectName("miniBtn")
        self.btn_pl_rename.setIcon(_btn_icon("refresh",12,"#20B2AA")); self.btn_pl_rename.setIconSize(QSize(12,12))
        pbr.addWidget(self.btn_pl_new); pbr.addWidget(self.btn_pl_rename); pbr.addWidget(self.btn_pl_del)
        lc.addLayout(pbr)
        pv.addLayout(lc)
        # Right: tracks in selected playlist
        rc=QVBoxLayout(); rc.setSpacing(8)
        rt=QLabel("TRACKS IN PLAYLIST"); rt.setObjectName("secLabel"); rc.addWidget(rt)
        self.pl_track_list=QListWidget(); self.pl_track_list.setObjectName("playlist")
        self.pl_track_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rc.addWidget(self.pl_track_list)
        tbr=QHBoxLayout(); tbr.setSpacing(6)
        self.btn_pl_play=QPushButton("Play Playlist"); self.btn_pl_play.setObjectName("actBtn")
        self.btn_pl_play.setIcon(_btn_icon("play",13,"#20B2AA")); self.btn_pl_play.setIconSize(QSize(13,13))
        self.btn_pl_rem=QPushButton("Remove Track"); self.btn_pl_rem.setObjectName("actBtn")
        self.btn_pl_rem.setIcon(_btn_icon("delete",13,"#20B2AA")); self.btn_pl_rem.setIconSize(QSize(13,13))
        self.btn_pl_export=QPushButton("Export M3U"); self.btn_pl_export.setObjectName("actBtn")
        tbr.addWidget(self.btn_pl_play); tbr.addWidget(self.btn_pl_rem); tbr.addWidget(self.btn_pl_export); tbr.addStretch()
        rc.addLayout(tbr)
        pv.addLayout(rc,stretch=1)
        return page

    # ---- Radio page ----
    def _page_radio(self):
        page=QWidget(); pv=QVBoxLayout(page); pv.setContentsMargins(28,22,28,22); pv.setSpacing(14)
        hdr=QHBoxLayout()
        th=QLabel("INTERNET RADIO"); th.setObjectName("secLabel"); hdr.addWidget(th); hdr.addStretch()
        self.lbl_radio_live=QLabel(""); self.lbl_radio_live.setStyleSheet("font-size:10px;color:#2DD4BF;font-family:Consolas;padding:0 8px;background:transparent;")
        hdr.addWidget(self.lbl_radio_live)
        self.btn_radio_add=QPushButton("Add Station"); self.btn_radio_add.setObjectName("actBtn")
        self.btn_radio_add.setIcon(_btn_icon("plus",13,"#20B2AA")); self.btn_radio_add.setIconSize(QSize(13,13))
        hdr.addWidget(self.btn_radio_add)
        pv.addLayout(hdr)

        self.radio_table=QTableWidget(0,3)
        self.radio_table.setHorizontalHeaderLabels(["Station","Genre","URL"])
        self.radio_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.ResizeToContents)
        self.radio_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents)
        self.radio_table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.Stretch)
        self.radio_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.radio_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.radio_table.verticalHeader().setDefaultSectionSize(36)
        self.radio_table.verticalHeader().setVisible(False)
        self.radio_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pv.addWidget(self.radio_table)

        rbr=QHBoxLayout(); rbr.setSpacing(8)
        self.btn_radio_play=QPushButton("Play Station"); self.btn_radio_play.setObjectName("actBtn")
        self.btn_radio_play.setIcon(_btn_icon("play",13,"#20B2AA")); self.btn_radio_play.setIconSize(QSize(13,13))
        self.btn_radio_stop=QPushButton("Stop"); self.btn_radio_stop.setObjectName("actBtn")
        self.btn_radio_stop.setIcon(_btn_icon("stop",13,"#20B2AA")); self.btn_radio_stop.setIconSize(QSize(13,13))
        self.btn_radio_del=QPushButton("Remove"); self.btn_radio_del.setObjectName("actBtn")
        self.btn_radio_del.setIcon(_btn_icon("delete",13,"#20B2AA")); self.btn_radio_del.setIconSize(QSize(13,13))
        self.lbl_radio_status=QLabel("Not playing"); self.lbl_radio_status.setStyleSheet("font-size:11px;color:#475569;font-family:Consolas;padding-left:8px;")
        rbr.addWidget(self.btn_radio_play); rbr.addWidget(self.btn_radio_stop); rbr.addWidget(self.btn_radio_del)
        rbr.addStretch(); rbr.addWidget(self.lbl_radio_status)
        pv.addLayout(rbr)
        self._populate_radio_table()
        return page

    def _populate_radio_table(self):
        self.radio_table.setRowCount(0)
        for s in self._radio_stations:
            r=self.radio_table.rowCount(); self.radio_table.insertRow(r)
            self.radio_table.setItem(r,0,QTableWidgetItem(s["name"]))
            self.radio_table.setItem(r,1,QTableWidgetItem(s.get("genre","")))
            self.radio_table.setItem(r,2,QTableWidgetItem(s["url"]))

    # ---- Podcasts page ----
    def _page_podcasts(self):
        page=QWidget(); pv=QHBoxLayout(page); pv.setContentsMargins(28,22,28,22); pv.setSpacing(16)
        lc=QVBoxLayout(); lc.setSpacing(8)
        lt=QLabel("SUBSCRIPTIONS"); lt.setObjectName("secLabel"); lc.addWidget(lt)
        self.pod_list=QListWidget(); self.pod_list.setObjectName("playlist")
        self.pod_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pod_list.setMaximumWidth(220); lc.addWidget(self.pod_list)
        pbr=QHBoxLayout(); pbr.setSpacing(6)
        self.lbl_pod_loading = QLabel(""); self.lbl_pod_loading.setStyleSheet("font-size:10px;color:#20B2AA;font-family:Consolas;padding:2px 0;background:transparent;")
        self.btn_pod_sub=QPushButton("Subscribe"); self.btn_pod_sub.setObjectName("miniBtn")
        self.btn_pod_sub.setIcon(_btn_icon("plus",12,"#20B2AA")); self.btn_pod_sub.setIconSize(QSize(12,12))
        self.btn_pod_refresh=QPushButton("Refresh"); self.btn_pod_refresh.setObjectName("miniBtn")
        self.btn_pod_refresh.setIcon(_btn_icon("refresh",12,"#20B2AA")); self.btn_pod_refresh.setIconSize(QSize(12,12))
        self.btn_pod_unsub=QPushButton("Remove"); self.btn_pod_unsub.setObjectName("miniBtn")
        self.btn_pod_unsub.setIcon(_btn_icon("delete",12,"#20B2AA")); self.btn_pod_unsub.setIconSize(QSize(12,12))
        pbr.addWidget(self.btn_pod_sub); pbr.addWidget(self.btn_pod_refresh); pbr.addWidget(self.btn_pod_unsub)
        lc.addLayout(pbr); lc.addWidget(self.lbl_pod_loading); pv.addLayout(lc)

        rc=QVBoxLayout(); rc.setSpacing(8)
        et=QLabel("EPISODES"); et.setObjectName("secLabel"); rc.addWidget(et)
        self.pod_ep_table=QTableWidget(0,4)
        self.pod_ep_table.setHorizontalHeaderLabels(["Title","Published","Duration","Listened"])
        self.pod_ep_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.pod_ep_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents)
        self.pod_ep_table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.Fixed); self.pod_ep_table.setColumnWidth(2,72)
        self.pod_ep_table.horizontalHeader().setSectionResizeMode(3,QHeaderView.ResizeMode.Fixed); self.pod_ep_table.setColumnWidth(3,72)
        self.pod_ep_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.pod_ep_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.pod_ep_table.verticalHeader().setDefaultSectionSize(34)
        self.pod_ep_table.verticalHeader().setVisible(False)
        self.pod_ep_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rc.addWidget(self.pod_ep_table)
        ebr=QHBoxLayout(); ebr.setSpacing(6)
        self.btn_pod_play=QPushButton("Play Episode"); self.btn_pod_play.setObjectName("actBtn")
        self.btn_pod_play.setIcon(_btn_icon("play",13,"#20B2AA")); self.btn_pod_play.setIconSize(QSize(13,13))
        self.btn_pod_dl=QPushButton("Download"); self.btn_pod_dl.setObjectName("actBtn")
        self.btn_pod_dl.setIcon(_btn_icon("download",13,"#20B2AA")); self.btn_pod_dl.setIconSize(QSize(13,13))
        self.lbl_pod_status=QLabel(""); self.lbl_pod_status.setStyleSheet("font-size:11px;color:#475569;font-family:Consolas;padding-left:8px;")
        ebr.addWidget(self.btn_pod_play); ebr.addWidget(self.btn_pod_dl); ebr.addStretch(); ebr.addWidget(self.lbl_pod_status)
        rc.addLayout(ebr); pv.addLayout(rc,stretch=1)
        return page

    # ---- EQ page ----
    def _page_eq(self):
        page=QWidget(); pv=QVBoxLayout(page); pv.setContentsMargins(28,22,28,22); pv.setSpacing(18)

        hdr=QHBoxLayout()
        lt=QLabel("10-BAND EQUALIZER"); lt.setObjectName("secLabel"); hdr.addWidget(lt); hdr.addStretch()
        self.eq_preset=QComboBox(); self.eq_preset.addItem("Custom")
        for n in PRESETS: self.eq_preset.addItem(n)
        self.eq_preset.setFixedWidth(140); hdr.addWidget(self.eq_preset)
        self.btn_eq_reset=QPushButton("Reset"); self.btn_eq_reset.setObjectName("actBtn")
        self.btn_eq_reset.setFixedHeight(28); hdr.addWidget(self.btn_eq_reset)
        pv.addLayout(hdr)

        eq_card=QWidget(); eq_card.setObjectName("card")
        ec=QVBoxLayout(eq_card); ec.setContentsMargins(20,16,20,16); ec.setSpacing(12)
        br=QHBoxLayout(); br.setSpacing(6)
        for band in BANDS:
            col=QVBoxLayout(); col.setSpacing(4); col.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            vl=QLabel("+0"); vl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            vl.setStyleSheet("font-size:9px;font-family:Consolas;color:#334155;min-width:30px;padding:2px 0;")
            self._eq_labels[band]=vl; col.addWidget(vl)
            sl=QSlider(Qt.Orientation.Vertical); sl.setRange(-120,120); sl.setValue(0)
            sl.setFixedHeight(130); sl.setFixedWidth(28)
            sl.setTickPosition(QSlider.TickPosition.TicksBothSides); sl.setTickInterval(30)
            sl.valueChanged.connect(lambda v,b=band: self._eq_band(b,v))
            self._eq_sliders[band]=sl; col.addWidget(sl,alignment=Qt.AlignmentFlag.AlignHCenter)
            fl=QLabel(band); fl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            fl.setStyleSheet("font-size:9px;font-family:Consolas;color:#1E3A4A;padding:2px 0;")
            col.addWidget(fl); br.addLayout(col)
        ec.addLayout(br)

        # Extra DSP
        dsp=QHBoxLayout(); dsp.setSpacing(20)
        self.chk_comp=QCheckBox("Compressor"); dsp.addWidget(self.chk_comp)
        self.chk_cf=QCheckBox("Crossfeed"); dsp.addWidget(self.chk_cf)
        self.chk_rg=QCheckBox("ReplayGain"); self.chk_rg.setChecked(True); dsp.addWidget(self.chk_rg)
        dsp.addStretch()
        ec.addLayout(dsp)
        pv.addWidget(eq_card)
        pv.addStretch()
        return page

    # ---- Settings page ----
    def _page_settings(self):
        page=QWidget(); pv=QVBoxLayout(page); pv.setContentsMargins(0,0,0,0)
        sc=QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        c=QWidget(); cv=QVBoxLayout(c); cv.setContentsMargins(32,24,32,24); cv.setSpacing(18)

        def _make_form():
            f = QFormLayout(); f.setSpacing(14)
            f.setContentsMargins(20,18,20,18)
            f.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            f.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            return f

        # Playback
        g=QGroupBox("PLAYBACK"); f=_make_form()
        self.set_vol=QSpinBox(); self.set_vol.setRange(0,100); self.set_vol.setValue(self._settings.volume); self.set_vol.setSuffix(" %"); self.set_vol.setFixedWidth(100)
        self.set_cf=QSpinBox(); self.set_cf.setRange(0,12); self.set_cf.setValue(int(self._settings.crossfade_sec)); self.set_cf.setSuffix(" s"); self.set_cf.setFixedWidth(100)
        self.set_rg=QCheckBox("Enable ReplayGain"); self.set_rg.setChecked(self._settings.replaygain_enabled)
        self.set_backend=QComboBox(); self.set_backend.addItems(["auto","vlc","pygame"])
        self.set_backend.setCurrentText(self._settings.get("audio_backend","auto")); self.set_backend.setFixedWidth(140)
        f.addRow("Default Volume:",self.set_vol); f.addRow("Crossfade:",self.set_cf)
        f.addRow("Audio Backend:",self.set_backend); f.addRow("",self.set_rg)
        g.setLayout(f); cv.addWidget(g)

        # Library
        g2=QGroupBox("LIBRARY"); f2=_make_form()
        self.set_recurse=QCheckBox("Scan subfolders recursively"); self.set_recurse.setChecked(True)
        self.set_watch=QCheckBox("Watch folders for new files"); self.set_watch.setChecked(self._settings.watch_folders)
        self.set_autoscan=QCheckBox("Auto-scan on startup"); self.set_autoscan.setChecked(self._settings.auto_scan_on_start)
        self.set_art=QCheckBox("Cache album art"); self.set_art.setChecked(self._settings.cache_album_art)
        for chk in (self.set_recurse, self.set_watch, self.set_autoscan, self.set_art):
            f2.addRow("", chk)
        g2.setLayout(f2); cv.addWidget(g2)

        # Last.fm
        g3=QGroupBox("LAST.FM SCROBBLING"); f3=_make_form()
        self.set_lfm=QCheckBox("Enable Last.fm scrobbling"); self.set_lfm.setChecked(self._settings.lastfm_enabled)
        self.set_lfm_user=QLineEdit(self._settings.lastfm_username); self.set_lfm_user.setPlaceholderText("Username"); self.set_lfm_user.setMinimumWidth(220)
        self.set_lfm_key=QLineEdit(self._settings.lastfm_api_key); self.set_lfm_key.setPlaceholderText("API Key"); self.set_lfm_key.setEchoMode(QLineEdit.EchoMode.Password); self.set_lfm_key.setMinimumWidth(220)
        f3.addRow("",self.set_lfm); f3.addRow("Username:",self.set_lfm_user); f3.addRow("API Key:",self.set_lfm_key)
        g3.setLayout(f3); cv.addWidget(g3)

        # Lyrics
        g4=QGroupBox("LYRICS"); f4=_make_form()
        self.set_lyr=QCheckBox("Auto-fetch lyrics"); self.set_lyr.setChecked(self._settings.lyrics_auto_fetch)
        f4.addRow("",self.set_lyr)
        g4.setLayout(f4); cv.addWidget(g4)

        # Appearance
        g5=QGroupBox("APPEARANCE"); f5=_make_form()
        self.set_theme_combo=QComboBox(); self.set_theme_combo.addItems(["Dark","Light"])
        self.set_theme_combo.setCurrentText("Dark" if self._is_dark else "Light"); self.set_theme_combo.setFixedWidth(140)
        self.set_theme_combo.currentTextChanged.connect(lambda t: self._set_theme_by_name(t))
        self.set_mintray=QCheckBox("Minimize to system tray"); self.set_mintray.setChecked(self._settings.minimize_to_tray)
        f5.addRow("Theme:",self.set_theme_combo); f5.addRow("",self.set_mintray)
        g5.setLayout(f5); cv.addWidget(g5)

        # Save button
        sbr=QHBoxLayout(); sbr.setContentsMargins(0,4,0,0)
        self.btn_save_set=QPushButton("Save Settings"); self.btn_save_set.setObjectName("actBtn")
        self.btn_save_set.setFixedHeight(38); self.btn_save_set.setMinimumWidth(140)
        sbr.addStretch(); sbr.addWidget(self.btn_save_set); cv.addLayout(sbr)
        cv.addStretch(); sc.setWidget(c); pv.addWidget(sc)
        return page

    # ---- About page ----
    def _page_about(self):
        page=QWidget(); sc=QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        c=QWidget(); cv=QVBoxLayout(c); cv.setContentsMargins(48,32,48,32); cv.setSpacing(22)
        cv.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Logo
        logo=QLabel("Aurora"); logo.setStyleSheet("font-size:42px;font-weight:800;color:#20B2AA;letter-spacing:-1px;background:transparent;")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter); cv.addWidget(logo)
        sub=QLabel("Professional Audio Player"); sub.setStyleSheet("font-size:14px;color:#64748B;background:transparent;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter); cv.addWidget(sub)
        ver=QLabel("Version 2.0.0"); ver.setStyleSheet("font-size:11px;color:#475569;font-family:Consolas;background:transparent;")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter); cv.addWidget(ver)

        sep=QFrame(); sep.setFrameShape(QFrame.Shape.HLine); sep.setStyleSheet("background:#1E2D40;max-height:1px;margin:4px 0;"); cv.addWidget(sep)

        # Developer card
        dev=QGroupBox("DEVELOPED BY"); dl=QVBoxLayout(); dl.setContentsMargins(20,20,20,20); dl.setSpacing(12)

        name_lbl=QLabel("Aubrey Macpherson Kuseli Jnr")
        name_lbl.setStyleSheet("font-size:18px;font-weight:700;color:#20B2AA;background:transparent;padding:0;")
        dl.addWidget(name_lbl)

        email_lbl=QLabel("kuseli13@gmail.com")
        email_lbl.setStyleSheet("font-size:13px;color:#64748B;background:transparent;padding:0;")
        dl.addWidget(email_lbl)

        dl.addSpacing(6)

        # Social links row
        social_title=QLabel("CONNECT")
        social_title.setStyleSheet("font-size:9px;letter-spacing:2px;font-family:Consolas;color:#334155;background:transparent;padding:0;")
        dl.addWidget(social_title)

        socials=[
            ("facebook",  "Facebook",  "https://www.facebook.com/aubreykuseli.1999/"),
            ("linkedin",  "LinkedIn",  "https://mw.linkedin.com/in/aubrey-macpherson-kuseli-jnr-5a3233332"),
            ("github",    "GitHub",    "https://github.com/Aubreykuseli"),
        ]
        for icon_name, label_text, url in socials:
            row=QHBoxLayout(); row.setSpacing(8); row.setContentsMargins(0,0,0,0)
            icon_lbl=QLabel()
            icon_lbl.setPixmap(_icon_pixmap(icon_name, 14, "#20B2AA"))
            icon_lbl.setFixedSize(14,14)
            icon_lbl.setStyleSheet("background:transparent;")
            link=QLabel(f'<a href="{url}" style="color:#2DD4BF;text-decoration:none;">{label_text}</a>')
            link.setOpenExternalLinks(True)
            link.setStyleSheet("font-size:13px;background:transparent;padding:0;")
            url_hint=QLabel(url)
            url_hint.setStyleSheet("font-size:10px;color:#334155;font-family:Consolas;background:transparent;padding:0;")
            row.addWidget(icon_lbl)
            row.addWidget(link)
            row.addSpacing(6)
            row.addWidget(url_hint)
            row.addStretch()
            dl.addLayout(row)

        dev.setLayout(dl); cv.addWidget(dev)

        # Features
        feat=QGroupBox("FEATURES"); fl=QVBoxLayout(); fl.setContentsMargins(20,16,20,16); fl.setSpacing(7)
        features=[
            "Multi-format playback: MP3, FLAC, WAV, OGG, AAC, OPUS, WMA, AIFF, APE, WavPack",
            "10-band parametric equalizer with 12 preset curves",
            "Spectrum analyzer with peak hold",
            "Gapless playback with configurable crossfade",
            "Internet radio streaming (Icecast / HTTP)",
            "Podcast subscription and episode management",
            "Playlist management with M3U export",
            "Album art extraction and caching",
            "Last.fm scrobbling",
            "ReplayGain support",
            "WASAPI / ASIO support (via native DLLs)",
            "System tray integration",
            "Keyboard shortcut control",
        ]
        for f in features:
            lb=QLabel(f"  {chr(8226)}  {f}")
            lb.setStyleSheet("font-size:12px;color:#64748B;padding:3px 0;background:transparent;")
            fl.addWidget(lb)
        feat.setLayout(fl); cv.addWidget(feat)

        # License
        lic=QGroupBox("LICENSE"); ll=QVBoxLayout(); ll.setContentsMargins(20,16,20,16)
        lt=QLabel("MIT License — Free to use, modify, and distribute.\nCopyright (c) 2026 Aubrey Macpherson Kuseli Jnr")
        lt.setStyleSheet("font-size:12px;color:#64748B;line-height:1.6;background:transparent;"); lt.setWordWrap(True); ll.addWidget(lt)
        lic.setLayout(ll); cv.addWidget(lic)

        # Update checker
        upd=QGroupBox("UPDATES"); ul=QVBoxLayout(); ul.setContentsMargins(20,16,20,16); ul.setSpacing(10)
        upd_row=QHBoxLayout(); upd_row.setSpacing(12)
        self._lbl_update_status=QLabel("Version 2.0.0 — click to check for a newer release.")
        self._lbl_update_status.setStyleSheet("font-size:12px;color:#64748B;background:transparent;")
        self._lbl_update_status.setWordWrap(True)
        self._btn_check_update=QPushButton("Check for Update")
        self._btn_check_update.setObjectName("actBtn")
        self._btn_check_update.setFixedHeight(34)
        self._btn_check_update.setMinimumWidth(150)
        self._btn_check_update.setIcon(_btn_icon("refresh",13,"#20B2AA"))
        self._btn_check_update.setIconSize(QSize(13,13))
        self._btn_check_update.clicked.connect(self._check_for_update)
        upd_row.addWidget(self._lbl_update_status,stretch=1)
        upd_row.addWidget(self._btn_check_update)
        ul.addLayout(upd_row)
        upd.setLayout(ul); cv.addWidget(upd)

        cv.addStretch(); sc.setWidget(c)
        pl=QVBoxLayout(page); pl.setContentsMargins(0,0,0,0); pl.addWidget(sc)
        return page

    # ==========================================================================
    # CONNECT ALL SIGNALS
    # ==========================================================================
    def _connect(self):
        # Queue
        self.btn_addF.clicked.connect(self._add_files)
        self.btn_addD.clicked.connect(self._add_folder)
        self.btn_clr.clicked.connect(self._clear_queue)
        self.q_list.itemDoubleClicked.connect(lambda item: self._play_idx(item.data(Qt.ItemDataRole.UserRole)))

        # Transport
        self.btn_play.clicked.connect(self._toggle_play)
        self.btn_prev.clicked.connect(self._prev)
        self.btn_next.clicked.connect(self._next)
        self.btn_stop.clicked.connect(lambda: (self._engine.stop(), self._set_play_icon(False), self.spectrum.set_active(False), self.art.set_spin(False)))
        self.btn_shuf.toggled.connect(lambda v: setattr(self,"_shuffle",v))
        self.btn_rep.toggled.connect(lambda v: setattr(self,"_repeat",v))

        # Seek / volume
        self.wavebar.seeked.connect(lambda f: self._engine.seek(f*self._engine.duration) if self._engine.duration>0 else None)
        self.vol_sl.valueChanged.connect(self._on_vol)
        self.cf_sl.valueChanged.connect(lambda v: self.cf_vl.setText(f"{v}s"))

        # NP actions
        self.btn_like.clicked.connect(self._toggle_like)
        self.btn_addpl.clicked.connect(self._add_to_playlist_dialog)
        self.btn_info.clicked.connect(self._show_info)

        # Library
        self.lib_search.textChanged.connect(self._lib_search)
        self.btn_lib_scan.clicked.connect(self._add_folder)
        self.btn_lib_play.clicked.connect(self._lib_play_selected)
        self.btn_lib_add.clicked.connect(self._lib_add_selected)
        self.lib_table.itemDoubleClicked.connect(self._lib_dclick)

        # Playlists
        self.btn_pl_new.clicked.connect(self._pl_new)
        self.btn_pl_del.clicked.connect(self._pl_delete)
        self.btn_pl_rename.clicked.connect(self._pl_rename)
        self.btn_pl_play.clicked.connect(self._pl_play)
        self.btn_pl_rem.clicked.connect(self._pl_remove_track)
        self.btn_pl_export.clicked.connect(self._pl_export)
        self.pl_list.currentItemChanged.connect(self._pl_selected)
        self.pl_list.itemDoubleClicked.connect(self._pl_list_dclick)
        self.pl_track_list.itemDoubleClicked.connect(self._pl_track_dclick)

        # Radio
        self.btn_radio_add.clicked.connect(self._radio_add)
        self.btn_radio_play.clicked.connect(self._radio_play)
        self.btn_radio_stop.clicked.connect(self._radio_stop)
        self.btn_radio_del.clicked.connect(self._radio_del)

        # Podcasts
        self.btn_pod_sub.clicked.connect(self._pod_subscribe)
        self.btn_pod_refresh.clicked.connect(self._pod_refresh)
        self.btn_pod_unsub.clicked.connect(self._pod_unsubscribe)
        self.btn_pod_play.clicked.connect(self._pod_play)
        self.btn_pod_dl.clicked.connect(self._pod_download)
        self.pod_list.currentItemChanged.connect(self._pod_selected)
        self.pod_ep_table.itemDoubleClicked.connect(self._pod_ep_dclick)

        # EQ
        self.eq_preset.currentTextChanged.connect(self._eq_preset)
        self.btn_eq_reset.clicked.connect(self._eq_reset)

        # Settings
        self.btn_save_set.clicked.connect(self._save_settings)

        # Engine — sync volume from saved settings
        saved_vol = self._settings.volume
        self._engine.volume = saved_vol
        self.vol_sl.setValue(saved_vol)
        self.vol_vl.setText(f"{saved_vol}%")
        bn = getattr(self._engine,"_backend_name","?")
        self._sb.showMessage(f"Audio engine: {bn}  —  Add files or a folder to begin")

    def _shortcuts(self):
        for key,fn in [
            ("Space",self._toggle_play),("Ctrl+Right",self._next),("Ctrl+Left",self._prev),
            ("Ctrl+O",self._add_files),("Ctrl+Shift+O",self._add_folder),
            ("Ctrl+Up",lambda: self.vol_sl.setValue(min(100,self.vol_sl.value()+5))),
            ("Ctrl+Down",lambda: self.vol_sl.setValue(max(0,self.vol_sl.value()-5))),
            ("Ctrl+L",self._toggle_like),
            ("Ctrl+M",self._show_mini_player),
        ]:
            QShortcut(QKeySequence(key),self).activated.connect(fn)

    def _tray(self):
        try:
            self._tray_icon=QSystemTrayIcon(self)
            _tray_px = _icon_pixmap("music", 32, "#20B2AA")
            self._tray_icon.setIcon(QIcon(_tray_px))
            m=QMenu()
            m.addAction("Play / Pause",self._toggle_play)
            m.addAction("Next",self._next); m.addAction("Previous",self._prev)
            m.addSeparator(); m.addAction("Show",self.show); m.addAction("Quit",self.close)
            self._tray_icon.setContextMenu(m)
            self._tray_icon.activated.connect(lambda r: self.show() if r==QSystemTrayIcon.ActivationReason.DoubleClick else None)
            self._tray_icon.show()
        except Exception: pass

    # ==========================================================================
    # MINI PLAYER
    # ==========================================================================
    def _show_mini_player(self):
        """Hide main window and show the compact floating mini player."""
        if self._mini_player is None:
            self._mini_player = MiniPlayer(self._theme)
            self._mini_player.sig_play.connect(self._toggle_play)
            self._mini_player.sig_prev.connect(self._prev)
            self._mini_player.sig_next.connect(self._next)
            self._mini_player.sig_stop.connect(lambda: (
                self._engine.stop(),
                self._set_play_icon(False),
                self.spectrum.set_active(False),
                self.art.set_spin(False),
            ))
            self._mini_player.sig_vol.connect(self._on_vol)
            self._mini_player.sig_seek.connect(
                lambda f: self._engine.seek(f * self._engine.duration)
                if self._engine.duration > 0 else None)
            self._mini_player.sig_shuf.connect(lambda v: (
                setattr(self, "_shuffle", v),
                self.btn_shuf.setChecked(v),
            ))
            self._mini_player.sig_rep.connect(lambda v: (
                setattr(self, "_repeat", v),
                self.btn_rep.setChecked(v),
            ))
            self._mini_player.sig_close.connect(self._hide_mini_player)

        # Position: bottom-right of screen
        screen = self.screen().availableGeometry()
        self._mini_player.move(
            screen.right()  - self._mini_player.width()  - 24,
            screen.bottom() - self._mini_player.height() - 24,
        )

        # Sync full state into mini player
        self._mini_player.set_volume(self.vol_sl.value())
        self._mini_player.set_shuffle(self._shuffle)
        self._mini_player.set_repeat(self._repeat)
        if self._current_idx >= 0 and self._tracks:
            t = self._tracks[self._current_idx]
            self._mini_player.update_track(t.title or t.path.stem, t.artist or "")
            # Pass current album art if available
            self._mini_player.set_art(self.art._px)
        else:
            self._mini_player.update_track("No track", "")
            self._mini_player.set_art(None)
        self._mini_player.set_playing(self._engine.state == PlaybackState.PLAYING)

        self._mini_player.show()
        self.hide()

    def _hide_mini_player(self):
        """Restore main window from mini player."""
        if self._mini_player:
            self._mini_player.hide()
        self.show()
        self.raise_()
        self.activateWindow()

    def _update_mini_player(self):
        """Called from _update_pos and _update_np to keep mini player in sync."""
        if self._mini_player is None or not self._mini_player.isVisible():
            return
        pos = self._engine.position
        dur = self._engine.duration or 1.0
        self._mini_player.set_progress(
            pos / dur,
            pos_str=_fmt(pos),
            dur_str=_fmt(self._engine.duration),
        )
        self._mini_player.set_playing(self._engine.state == PlaybackState.PLAYING)
        self._mini_player.set_volume(self.vol_sl.value())

    # ==========================================================================
    # NAV
    # ==========================================================================
    def _nav_click(self):
        btn=self.sender(); pid=btn.property("pid")
        pmap={"np":0,"lib":1,"pl":2,"radio":3,"pod":4,"eq":5,"set":6,"about":7}
        tmap={"np":"Now Playing","lib":"Library","pl":"Playlists","radio":"Radio",
              "pod":"Podcasts","eq":"Equalizer","set":"Settings","about":"About Aurora"}
        for b in self._nav_btns: b.setChecked(b is btn)
        self._stack.setCurrentIndex(pmap.get(pid,0))
        self.lbl_page.setText(tmap.get(pid,""))
        if pid=="lib" and self._lib_table_dirty:
            self._refresh_lib_table()

    # ==========================================================================
    # FILE / SCAN
    # ==========================================================================
    def _add_files(self):
        paths,_=QFileDialog.getOpenFileNames(self,"Add Audio Files","","Audio Files (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.wma *.aiff *.ape *.wv)")
        added=sum(1 for p in paths if self._add_track(Path(p)))
        if added:
            self._lib_table_dirty = True
            self._update_stats(); self._sb.showMessage(f"Added {added} track(s)  |  {len(self._tracks)} in queue")
            if self._current_idx<0: self._play_idx(0)

    def _add_folder(self):
        folder=QFileDialog.getExistingDirectory(self,"Add Music Folder")
        if folder: self._start_scan([folder])

    def open_path(self,path: Path):
        if path.is_file() and path.suffix.lower() in SUPPORTED:
            self._add_track(path); self._update_stats()
            if self._current_idx<0: self._play_idx(0)
        elif path.is_dir(): self._start_scan([str(path)])

    def _add_track(self,path: Path) -> bool:
        if any(t.path==path for t in self._tracks): return False
        tags=read_tags(path)
        t=Track(path=path,title=tags.get("title",path.stem),artist=tags.get("artist",""),
                album=tags.get("album",""),duration=float(tags.get("duration",0)),
                format=tags.get("format",path.suffix.upper().lstrip(".")),
                bitrate=int(tags.get("bitrate",0)),sample_rate=int(tags.get("sample_rate",44100)),
                bit_depth=int(tags.get("bit_depth",16)),replay_gain=float(tags.get("replay_gain",0)))
        self._tracks.append(t)
        title=t.title or path.stem; artist=t.artist or "Unknown"; dur=_fmt(t.duration)
        item=QListWidgetItem(f"{title}\n{artist}  •  {dur}  •  {t.format}")
        item.setData(Qt.ItemDataRole.UserRole,len(self._tracks)-1)
        self.q_list.addItem(item)
        return True

    def _clear_queue(self):
        if not self._tracks: return
        r=QMessageBox.question(self,"Clear Queue","Remove all tracks from the queue?",
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if r!=QMessageBox.StandardButton.Yes: return
        self._engine.stop(); self._tracks.clear(); self.q_list.clear()
        self._current_idx=-1
        self.spectrum.set_active(False); self.art.set_spin(False)
        self.lbl_loading.setText(""); self.lbl_np_live.setText("NOW PLAYING")
        self._update_np(None); self._update_stats()
        self._sb.showMessage("Queue cleared")

    def _start_scan(self,folders):
        if self._scanner: self._scanner.cancel()
        if self._scan_thread: self._scan_thread.quit(); self._scan_thread.wait(1000)
        self._scanner=ScanWorker(folders); self._scan_thread=QThread()
        self._scanner.moveToThread(self._scan_thread)
        self._scan_thread.started.connect(self._scanner.run)
        self._scanner.found.connect(self._on_found)
        self._scanner.progress.connect(lambda d,t: (self.scan_bar.setRange(0,t), self.scan_bar.setValue(d), self._sb.showMessage(f"Scanning {d}/{t}...")))
        self._scanner.done.connect(self._on_scan_done)
        self.scan_bar.setRange(0,0); self.scan_bar.setVisible(True)
        self.q_list.setUpdatesEnabled(False)   # batch: re-enabled in _on_scan_done
        self._sb.showMessage("Scanning..."); self._scan_thread.start()

    def _on_found(self,p):
        self._add_track(Path(p))
        # Only auto-start if idle — don't interrupt current playback
        if (self._current_idx < 0
                and self._tracks
                and self._engine.state == PlaybackState.STOPPED):
            self._play_idx(0)

    def _on_scan_done(self,count):
        self.q_list.setUpdatesEnabled(True)   # re-enable after bulk insert
        self.scan_bar.setVisible(False); self._update_stats()
        self._sb.showMessage(f"Scan complete  |  {count} tracks found  |  {len(self._tracks)} in queue")
        self._lib_table_dirty = True   # defer rebuild until lib page is opened

    # ==========================================================================
    # PLAYBACK
    # ==========================================================================
    def _toggle_play(self):
        if self._current_idx<0:
            if self._tracks: self._play_idx(0)
            return
        state = self._engine.state
        if state == PlaybackState.PLAYING:
            # Currently playing → PAUSE (do NOT restart)
            self._engine.pause(); self._set_play_icon(False)
            self.spectrum.set_active(False); self.art.set_spin(False)
        elif state == PlaybackState.PAUSED:
            # Was paused → RESUME
            self._engine.play(); self._set_play_icon(True)
            self.spectrum.set_active(True); self.art.set_spin(True)
        else:
            # Stopped → play current or first
            if 0 <= self._current_idx < len(self._tracks):
                self._play_idx(self._current_idx)
            elif self._tracks:
                self._play_idx(0)

    def _set_play_icon(self,playing: bool):
        if playing:
            self.btn_play.setIcon(_btn_icon("pause",22,"#ffffff")); self.btn_play.setIconSize(QSize(22,22))
        else:
            self.btn_play.setIcon(_btn_icon("play",22,"#ffffff")); self.btn_play.setIconSize(QSize(22,22))

    def _next(self):
        if not self._tracks: return
        if self._shuffle: idx=random.randint(0,len(self._tracks)-1)
        elif self._current_idx<len(self._tracks)-1: idx=self._current_idx+1
        elif self._repeat: idx=0
        else: self._sb.showMessage("End of queue"); return
        self._play_idx(idx)

    def _prev(self):
        if not self._tracks: return
        if self._engine.position>3.: self._engine.seek(0)
        else: self._play_idx(max(0,self._current_idx-1))

    def _on_vol(self, v: int):
        """Central volume handler — called by both main slider and mini player slider."""
        self._engine.volume = v
        self.vol_vl.setText(f"{v}%")
        # Sync main slider without re-firing this handler
        if self.vol_sl.value() != v:
            self.vol_sl.blockSignals(True)
            self.vol_sl.setValue(v)
            self.vol_sl.blockSignals(False)
        # Sync mini player slider without re-firing this handler
        if self._mini_player:
            self._mini_player.set_volume(v)

    def _update_pos(self):
        if self._engine.state not in (PlaybackState.PLAYING, PlaybackState.PAUSED): return
        pos=self._engine.position; dur=self._engine.duration or 1.
        self.wavebar.set_progress(pos/dur)
        self.lbl_el.setText(_fmt(pos)); self.lbl_tot.setText(_fmt(self._engine.duration))
        self._update_mini_player()
        # Auto-advance: guard with a flag so we only fire once per track end
        if (pos > 0 and self._engine.duration > 0
                and pos >= self._engine.duration - 0.6
                and not getattr(self, "_advancing", False)):
            self._advancing = True
            self._next()

    def _play_idx(self, idx):
        self._advancing = False  # reset guard whenever we start a new track
        if not self._tracks or idx<0 or idx>=len(self._tracks): return
        self._current_idx=idx; self._is_radio=False
        t=self._tracks[idx]; self.q_list.setCurrentRow(idx)
        # Clear any LIVE badge left over from radio
        self.lbl_np_live.setText("NOW PLAYING")
        if hasattr(self, "lbl_radio_live"): self.lbl_radio_live.setText("")
        # Show loading state
        self.lbl_loading.setText("● Loading...")
        if self._engine.load(t.path):
            self._engine.play(); self._update_np(t); self._set_play_icon(True)
            self.lbl_loading.setText("")
            self.spectrum.set_active(True); self.art.set_spin(True)
            self._play_counts[str(t.path)]=self._play_counts.get(str(t.path),0)+1
            self.st_plays.setText(str(sum(self._play_counts.values())))
            self._sb.showMessage(f"Playing  •  {t.artist or 'Unknown'}  -  {t.title or t.path.stem}  •  {t.format}")
            pass  # engine info removed from UI
        else:
            self.lbl_loading.setText("")
            self._sb.showMessage(f"Cannot play: {t.path.name}")

    # ==========================================================================
    # NP DISPLAY
    # ==========================================================================
    def _update_np(self,track: Optional[Track]):
        if track is None:
            self.lbl_title.setText("No track loaded"); self.lbl_artist.setText("Add files or a folder to begin")
            self.lbl_album.setText(""); self.lbl_fmt.setText("—"); self._set_play_icon(False)
            self.setWindowTitle("Aurora"); self.art.set_art(None)
            if hasattr(self,"_tray_icon"): self._tray_icon.setToolTip("Aurora — No track loaded")
            return
        self.lbl_title.setText(track.title or track.path.stem)
        self.lbl_artist.setText(track.artist or "Unknown Artist")
        self.lbl_album.setText(track.album or "")
        self.lbl_fmt.setText(track.format or "—")
        self.setWindowTitle(f"{track.title or track.path.stem}  •  Aurora")
        if hasattr(self,"_tray_icon"):
            tip = f"{track.title or track.path.stem}"
            if track.artist: tip = f"{track.artist}  —  {tip}"
            self._tray_icon.setToolTip(f"Aurora  •  {tip}")
        # Sync mini player
        if self._mini_player:
            self._mini_player.update_track(track.title or track.path.stem, track.artist or "")
        random.seed(hash(str(track.path)))
        shape=[abs(random.gauss(.5,.26)) for _ in range(200)]
        pk=max(shape) or 1.; self.wavebar.set_shape([v/pk for v in shape])
        self.wavebar.set_progress(0.); random.seed()
        k=str(track.path)
        if k in self._liked:
            self.btn_like.setText("Liked"); self.btn_like.setChecked(True)
            self.btn_like.setIcon(_btn_icon("heart_filled",14,"#FB7185")); self.btn_like.setIconSize(QSize(14,14))
        else:
            self.btn_like.setText("Like"); self.btn_like.setChecked(False)
            self.btn_like.setIcon(_btn_icon("heart",14,"#20B2AA")); self.btn_like.setIconSize(QSize(14,14))
        try:
            from src.utils.tag_editor import extract_album_art
            art=extract_album_art(track.path,Path.home()/".aurora"/"art_cache")
            if art and art.exists():
                px=QPixmap(str(art))
                if not px.isNull():
                    self.art.set_art(px)
                    if self._mini_player:
                        self._mini_player.set_art(px)
                    return
        except Exception: pass
        self.art.set_art(None)
        if self._mini_player:
            self._mini_player.set_art(None)

    def _toggle_like(self):
        if self._current_idx<0: return
        k=str(self._tracks[self._current_idx].path)
        if k in self._liked:
            self._liked.discard(k); self.btn_like.setText("Like"); self.btn_like.setChecked(False)
            self.btn_like.setIcon(_btn_icon("heart",14,"#20B2AA")); self.btn_like.setIconSize(QSize(14,14))
        else:
            self._liked.add(k); self.btn_like.setText("Liked"); self.btn_like.setChecked(True)
            self.btn_like.setIcon(_btn_icon("heart_filled",14,"#FB7185")); self.btn_like.setIconSize(QSize(14,14))
        self._save_user_data()

    def _show_info(self):
        if self._current_idx<0: QMessageBox.information(self,"Info","No track loaded."); return
        t=self._tracks[self._current_idx]
        QMessageBox.information(self,"Track Info",
            f"Title:        {t.title}\nArtist:       {t.artist}\nAlbum:        {t.album}\n"
            f"Duration:     {_fmt(t.duration)}\nFormat:       {t.format}\n"
            f"Bitrate:      {t.bitrate} kbps\nSample rate:  {t.sample_rate} Hz\n"
            f"Bit depth:    {t.bit_depth}-bit\nReplayGain:   {t.replay_gain:+.1f} dB\n\nPath:\n{t.path}")

    # ==========================================================================
    # LIBRARY
    # ==========================================================================
    def _refresh_lib_table(self):
        self.lib_table.setUpdatesEnabled(False)   # batch updates for performance
        self.lib_table.setRowCount(0)
        for t in self._tracks:
            r=self.lib_table.rowCount(); self.lib_table.insertRow(r)
            self.lib_table.setItem(r,0,QTableWidgetItem(t.title or t.path.stem))
            self.lib_table.setItem(r,1,QTableWidgetItem(t.artist))
            self.lib_table.setItem(r,2,QTableWidgetItem(t.album))
            self.lib_table.setItem(r,3,QTableWidgetItem(_fmt(t.duration)))
            self.lib_table.setItem(r,4,QTableWidgetItem(t.format))
            self.lib_table.item(r,0).setData(Qt.ItemDataRole.UserRole,r)
        self.lib_table.setUpdatesEnabled(True)
        self.lbl_lib_count.setText(f"{self.lib_table.rowCount()} tracks")
        self._lib_table_dirty = False

    def _lib_search(self,text):
        """Debounce: only filter after 180 ms of inactivity."""
        self._lib_search_pending = text
        self._lib_search_timer.start()   # restart timer

    def _lib_search_execute(self):
        text = self._lib_search_pending
        for r in range(self.lib_table.rowCount()):
            match=not text or any(text.lower() in (self.lib_table.item(r,c) and self.lib_table.item(r,c).text() or "").lower() for c in range(4))
            self.lib_table.setRowHidden(r,not match)

    def _lib_play_selected(self):
        sel=self.lib_table.selectedItems()
        if not sel: return
        idx=self.lib_table.item(self.lib_table.currentRow(),0).data(Qt.ItemDataRole.UserRole)
        if idx is not None: self._play_idx(int(idx))

    def _lib_add_selected(self):
        rows = set(item.row() for item in self.lib_table.selectedItems())
        if not rows:
            return
        # Collect paths already in queue for a fast de-dupe check
        queue_paths = {t.path for t in self._tracks}
        added = 0
        for r in sorted(rows):
            cell = self.lib_table.item(r, 0)
            if cell is None: continue
            idx = cell.data(Qt.ItemDataRole.UserRole)
            if idx is None: continue
            t = self._tracks[idx]
            if t.path not in queue_paths:
                self._add_track(t.path)
                queue_paths.add(t.path)
                added += 1
        if added:
            self._lib_table_dirty = True
            self._update_stats()
            self._sb.showMessage(f"Added {added} track(s) to queue")
        else:
            self._sb.showMessage("Selected tracks are already in the queue")

    def _lib_dclick(self,item):
        idx=self.lib_table.item(item.row(),0).data(Qt.ItemDataRole.UserRole)
        if idx is not None:
            self._play_idx(int(idx))
            # Switch to Now Playing so user sees what started
            for btn in self._nav_btns:
                if btn.property("pid")=="np":
                    btn.click(); break

    # ==========================================================================
    # PLAYLISTS
    # ==========================================================================
    def _pl_new(self):
        name,ok=QInputDialog.getText(self,"New Playlist","Playlist name:")
        if ok and name.strip():
            name=name.strip()
            if name not in self._playlists:
                self._playlists[name]=[]; self.pl_list.addItem(name)
                self._save_user_data(); self._sb.showMessage(f"Playlist created: {name}")
            else: QMessageBox.warning(self,"Error","A playlist with that name already exists.")

    def _pl_delete(self):
        item=self.pl_list.currentItem()
        if not item: return
        name=item.text()
        if QMessageBox.question(self,"Delete",f"Delete playlist '{name}'?",
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            del self._playlists[name]; self.pl_list.takeItem(self.pl_list.row(item))
            self.pl_track_list.clear(); self._save_user_data()

    def _pl_rename(self):
        item=self.pl_list.currentItem()
        if not item:
            QMessageBox.information(self,"No Selection","Select a playlist to rename."); return
        old_name=item.text()
        new_name,ok=QInputDialog.getText(self,"Rename Playlist","New name:",text=old_name)
        if not ok: return
        new_name=new_name.strip()
        if not new_name:
            QMessageBox.warning(self,"Empty Name","Playlist name cannot be empty."); return
        if new_name==old_name: return
        if new_name in self._playlists:
            QMessageBox.warning(self,"Name Taken",f"A playlist named '{new_name}' already exists."); return
        # Rename: move dict entry, update list widget, invalidate tag cache keys
        self._playlists[new_name]=self._playlists.pop(old_name)
        item.setText(new_name)
        self._save_user_data()
        self._sb.showMessage(f"Playlist renamed: '{old_name}'  →  '{new_name}'")

    def _pl_selected(self,item):
        self.pl_track_list.clear()
        if not item: return
        name=item.text()
        for path_str in self._playlists.get(name,[]):
            # Use cached display string to avoid repeated disk reads
            if path_str not in self._pl_tag_cache:
                p=Path(path_str)
                try:
                    tags=read_tags(p)
                    self._pl_tag_cache[path_str]=f"{tags.get('title',p.stem)}  •  {tags.get('artist','')}"
                except Exception:
                    self._pl_tag_cache[path_str]=Path(path_str).stem
            self.pl_track_list.addItem(self._pl_tag_cache[path_str])

    def _pl_play(self):
        item=self.pl_list.currentItem()
        if not item: return
        name=item.text(); paths=self._playlists.get(name,[])
        if not paths: QMessageBox.information(self,"Empty","This playlist has no tracks."); return
        # Add all tracks to queue
        added=0
        for ps in paths:
            if self._add_track(Path(ps)): added+=1
        self._update_stats()
        if added>0 or self._current_idx<0: self._play_idx(max(0,len(self._tracks)-added))
        self._sb.showMessage(f"Playing playlist: {name}")

    def _pl_list_dclick(self, item):
        """Double-clicking a playlist name plays it immediately."""
        if item:
            self._pl_play()

    def _pl_track_dclick(self, item):
        """Double-clicking a track in the playlist adds it to queue and plays it."""
        if not item: return
        pl_item=self.pl_list.currentItem()
        if not pl_item: return
        name=pl_item.text()
        row=self.pl_track_list.row(item)
        paths=self._playlists.get(name,[])
        if row<0 or row>=len(paths): return
        path=Path(paths[row])
        # Add to queue if not already there
        self._add_track(path)
        self._update_stats(); self._lib_table_dirty=True
        # Find its index in queue and play
        for i,t in enumerate(self._tracks):
            if t.path==path:
                self._play_idx(i)
                # Navigate to Now Playing
                for btn in self._nav_btns:
                    if btn.property("pid")=="np":
                        btn.click(); break
                break
        self._sb.showMessage(f"Playing from playlist: {path.stem}")

    def _pl_remove_track(self):
        pl_item=self.pl_list.currentItem()
        if not pl_item: return
        name=pl_item.text(); tr_item=self.pl_track_list.currentItem()
        if not tr_item: return
        row=self.pl_track_list.row(tr_item)
        paths=self._playlists.get(name,[])
        if row<len(paths):
            removed=paths[row]
            self._playlists[name].pop(row)
            self._pl_tag_cache.pop(removed, None)   # invalidate cache entry
            self.pl_track_list.takeItem(row); self._save_user_data()

    def _add_to_playlist_dialog(self):
        if self._current_idx<0: return
        if not self._playlists:
            QMessageBox.information(self,"No Playlists","Create a playlist first in the Playlists page."); return
        name,ok=QInputDialog.getItem(self,"Add to Playlist","Choose playlist:",list(self._playlists.keys()),0,False)
        if ok and name:
            path_str=str(self._tracks[self._current_idx].path)
            if path_str not in self._playlists[name]:
                self._playlists[name].append(path_str); self._save_user_data()
                self._sb.showMessage(f"Added to playlist: {name}")

    def _pl_export(self):
        item=self.pl_list.currentItem()
        if not item: return
        name=item.text(); paths=self._playlists.get(name,[])
        if not paths: QMessageBox.information(self,"Empty","Nothing to export."); return
        out,_=QFileDialog.getSaveFileName(self,"Export Playlist",f"{name}.m3u","M3U Playlist (*.m3u)")
        if out:
            lines=["#EXTM3U"]
            for ps in paths:
                p=Path(ps)
                try:
                    tags=read_tags(p)
                    dur=int(tags.get('duration',0))
                    artist=tags.get('artist','')
                    title=tags.get('title',p.stem)
                except Exception:
                    dur=0; artist=""; title=p.stem
                lines.append(f"#EXTINF:{dur},{artist} - {title}")
                lines.append(ps)
            try:
                Path(out).write_text("\n".join(lines),encoding="utf-8")
                self._sb.showMessage(f"Exported {len(paths)} tracks to {out}")
            except Exception as e:
                QMessageBox.warning(self,"Export Error",f"Could not write file:\n{e}")

    # ==========================================================================
    # RADIO
    # ==========================================================================
    def _radio_add(self):
        dlg=QDialog(self); dlg.setWindowTitle("Add Radio Station"); dlg.resize(400,180)
        v=QVBoxLayout(dlg); f=QFormLayout(); f.setSpacing(10); f.setContentsMargins(14,14,14,14)
        name_e=QLineEdit(); name_e.setPlaceholderText("e.g. My Jazz Station")
        url_e=QLineEdit(); url_e.setPlaceholderText("http://stream.example.com/live.mp3")
        genre_e=QLineEdit(); genre_e.setPlaceholderText("e.g. Jazz")
        f.addRow("Name:",name_e); f.addRow("Stream URL:",url_e); f.addRow("Genre:",genre_e)
        v.addLayout(f)
        bb=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept); bb.rejected.connect(dlg.reject); v.addWidget(bb)
        if dlg.exec()==QDialog.DialogCode.Accepted and name_e.text().strip() and url_e.text().strip():
            s={"name":name_e.text().strip(),"url":url_e.text().strip(),"genre":genre_e.text().strip()}
            self._radio_stations.append(s); self._populate_radio_table()
            self._save_user_data(); self._sb.showMessage(f"Station added: {s['name']}")

    def _radio_play(self):
        row=self.radio_table.currentRow()
        if row<0: QMessageBox.information(self,"Select Station","Please select a station first."); return
        s=self._radio_stations[row]
        self.lbl_radio_status.setText(f"Connecting to {s['name']}...")
        self._engine.stop()
        if not self._engine.load_url(s["url"]):
            self.lbl_radio_status.setText("Connection failed")
            QMessageBox.warning(self,"No Backend","No audio backend available for streaming."); return
        try:
            self._engine.play()
            self._is_radio=True; self._radio_name=s["name"]
            self._advancing=False
            self.lbl_title.setText(s["name"]); self.lbl_artist.setText("Live Radio Stream")
            self.lbl_album.setText(s.get("genre","")); self.lbl_fmt.setText("RADIO")
            self.lbl_np_live.setText("● LIVE")
            self.spectrum.set_active(True); self.art.set_spin(False)
            self._set_play_icon(True)
            self.lbl_radio_status.setText(f"● Playing: {s['name']}")
            self.lbl_radio_live.setText("● LIVE")
            self._sb.showMessage(f"Streaming: {s['name']}")
            self.setWindowTitle(f"{s['name']}  •  Aurora")
        except Exception as e:
            self.lbl_radio_status.setText("Connection failed")
            QMessageBox.warning(self,"Stream Error",f"Could not connect to stream:\n{e}")

    def _radio_stop(self):
        self._engine.stop(); self._set_play_icon(False)
        self.spectrum.set_active(False); self.art.set_spin(False)
        self.lbl_radio_status.setText("Stopped")
        self.lbl_np_live.setText("NOW PLAYING")
        self.lbl_radio_live.setText("")
        self._is_radio=False
        self._sb.showMessage("Radio stopped")

    def _radio_del(self):
        row=self.radio_table.currentRow()
        if row<0: return
        if row<len(BUILTIN_STATIONS):
            QMessageBox.information(self,"Built-in","Cannot remove built-in stations."); return
        s=self._radio_stations.pop(row); self._populate_radio_table()
        self._save_user_data(); self._sb.showMessage(f"Removed: {s['name']}")

    # ==========================================================================
    # PODCASTS
    # ==========================================================================
    def _pod_subscribe(self):
        url,ok=QInputDialog.getText(self,"Subscribe","Enter RSS feed URL:")
        if not ok or not url.strip(): return
        url=url.strip(); self._sb.showMessage("Fetching feed...")
        try:
            import feedparser  # type: ignore
            feed=feedparser.parse(url)
            title=feed.feed.get("title","Unknown Podcast")
            episodes=[]
            for entry in feed.entries[:50]:
                audio_url=""
                for enc in entry.get("enclosures",[]):
                    if enc.get("type","").startswith("audio"): audio_url=enc.get("href",""); break
                if audio_url:
                    episodes.append({"title":entry.get("title","Untitled"),"url":audio_url,
                                     "published":entry.get("published",""),"listened":False,
                                     "duration":entry.get("itunes_duration","0:00")})
            self._podcasts[title]={"url":url,"episodes":episodes}
            self.pod_list.addItem(title); self._save_user_data()
            self._sb.showMessage(f"Subscribed: {title}  ({len(episodes)} episodes)")
        except ImportError:
            QMessageBox.warning(self,"Missing Library","feedparser not installed.\nRun: pip install feedparser")
        except Exception as e:
            QMessageBox.warning(self,"Feed Error",f"Could not load feed:\n{e}")

    def _pod_refresh(self):
        item=self.pod_list.currentItem()
        if not item: QMessageBox.information(self,"Select","Select a podcast first."); return
        title=item.text()
        if title not in self._podcasts: return
        url=self._podcasts[title]["url"]
        self._sb.showMessage(f"Refreshing {title}...")
        try:
            import feedparser  # type: ignore
            feed=feedparser.parse(url)
            episodes=[]
            for entry in feed.entries[:50]:
                audio_url=""
                for enc in entry.get("enclosures",[]):
                    if enc.get("type","").startswith("audio"): audio_url=enc.get("href",""); break
                if audio_url:
                    episodes.append({"title":entry.get("title","Untitled"),"url":audio_url,
                                     "published":entry.get("published",""),"listened":False,
                                     "duration":entry.get("itunes_duration","0:00")})
            self._podcasts[title]["episodes"]=episodes
            self._pod_selected(item); self._save_user_data()
            self._sb.showMessage(f"Refreshed: {title}  ({len(episodes)} episodes)")
        except Exception as e:
            self._sb.showMessage(f"Refresh failed: {e}")

    def _pod_unsubscribe(self):
        item=self.pod_list.currentItem()
        if not item: return
        title=item.text()
        if QMessageBox.question(self,"Unsubscribe",f"Remove '{title}'?",
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self._podcasts.pop(title, None)
            self.pod_list.takeItem(self.pod_list.row(item))
            self.pod_ep_table.setRowCount(0); self._save_user_data()

    def _pod_selected(self,item):
        self.pod_ep_table.setRowCount(0)
        if not item: return
        title=item.text()
        if title not in self._podcasts: return
        for ep in self._podcasts[title]["episodes"]:
            r=self.pod_ep_table.rowCount(); self.pod_ep_table.insertRow(r)
            self.pod_ep_table.setItem(r,0,QTableWidgetItem(ep["title"]))
            self.pod_ep_table.setItem(r,1,QTableWidgetItem(ep.get("published","")[:16]))
            self.pod_ep_table.setItem(r,2,QTableWidgetItem(str(ep.get("duration","—"))))
            self.pod_ep_table.setItem(r,3,QTableWidgetItem("Yes" if ep.get("listened") else "No"))
            self.pod_ep_table.item(r,0).setData(Qt.ItemDataRole.UserRole,ep)

    def _pod_ep_dclick(self, item):
        """Double-clicking an episode row plays it immediately."""
        if item:
            self._pod_play()
            # Navigate to Now Playing
            for btn in self._nav_btns:
                if btn.property("pid") == "np":
                    btn.click(); break

    def _pod_play(self):
        item=self.pod_list.currentItem()
        if not item: return
        ep_item=self.pod_ep_table.item(self.pod_ep_table.currentRow(),0)
        if not ep_item: QMessageBox.information(self,"Select","Select an episode first."); return
        ep=ep_item.data(Qt.ItemDataRole.UserRole)
        if not ep: return
        url=ep.get("url","")
        if not url: return
        self._engine.stop()
        if not self._engine.load_url(url):
            QMessageBox.warning(self,"Error","No audio backend available for streaming."); return
        try:
            self._engine.play()
            self._advancing=False
            pod_name=item.text()
            self.lbl_title.setText(ep["title"]); self.lbl_artist.setText(pod_name)
            self.lbl_album.setText(""); self.lbl_fmt.setText("PODCAST")
            self.lbl_np_live.setText("PODCAST"); self.lbl_radio_live.setText("")
            self.spectrum.set_active(True); self.art.set_spin(False)
            self._set_play_icon(True)
            ep["listened"]=True; self._pod_selected(item)
            self._sb.showMessage(f"Playing episode: {ep['title']}")
            self.setWindowTitle(f"{ep['title']}  •  Aurora")
        except Exception as e:
            QMessageBox.warning(self,"Error",f"Could not play episode:\n{e}")

    def _pod_download(self):
        item=self.pod_list.currentItem()
        if not item: return
        ep_item=self.pod_ep_table.item(self.pod_ep_table.currentRow(),0)
        if not ep_item: return
        ep=ep_item.data(Qt.ItemDataRole.UserRole)
        if not ep: return
        url=ep.get("url",""); title=ep.get("title","episode")
        dest,_=QFileDialog.getSaveFileName(self,"Save Episode",f"{title}.mp3","Audio Files (*.mp3 *.m4a *.ogg)")
        if not dest: return
        def dl():
            try:
                self.lbl_pod_status.setText("Downloading...")
                urllib.request.urlretrieve(url,dest)
                self.lbl_pod_status.setText("Downloaded!")
                self._sb.showMessage(f"Episode saved: {dest}")
            except Exception as e:
                self.lbl_pod_status.setText(f"Error: {e}")
        threading.Thread(target=dl,daemon=True).start()

    # ==========================================================================
    # EQUALIZER
    # ==========================================================================
    def _eq_band(self,band,raw):
        db=raw/10.
        self._eq_state.set_band(band,db)
        db_clamped = self._eq_state.bands[band]   # after clamp in set_band
        sign="+" if db_clamped>=0 else ""
        # Show one decimal only when non-zero fractional part
        disp = f"{sign}{db_clamped:.1f}" if db_clamped % 1 else f"{sign}{int(db_clamped)}"
        self._eq_labels[band].setText(disp)
        color="#20B2AA" if db_clamped!=0 else "#334155"
        self._eq_labels[band].setStyleSheet(
            f"font-size:9px;font-family:Consolas;color:{color};min-width:30px;padding:2px 0;")
        self._engine.apply_equalizer(self._eq_state.bands)
        self.eq_preset.blockSignals(True); self.eq_preset.setCurrentText("Custom"); self.eq_preset.blockSignals(False)

    def _eq_preset(self,name):
        if name=="Custom": return
        if self._eq_state.set_preset(name):
            for band in BANDS:
                sl=self._eq_sliders[band]; sl.blockSignals(True)
                sl.setValue(int(self._eq_state.bands[band]*10)); sl.blockSignals(False)
                db=self._eq_state.bands[band]; sign="+" if db>=0 else ""
                disp = f"{sign}{db:.1f}" if db % 1 else f"{sign}{int(db)}"
                self._eq_labels[band].setText(disp)
                color="#20B2AA" if db!=0 else "#334155"
                self._eq_labels[band].setStyleSheet(
                    f"font-size:9px;font-family:Consolas;color:{color};min-width:30px;padding:2px 0;")
            self._engine.apply_equalizer(self._eq_state.bands)

    def _eq_reset(self):
        self._eq_state.reset()
        for band in BANDS:
            self._eq_sliders[band].blockSignals(True); self._eq_sliders[band].setValue(0)
            self._eq_sliders[band].blockSignals(False); self._eq_labels[band].setText("+0")
        self._engine.apply_equalizer(self._eq_state.bands); self.eq_preset.setCurrentText("Flat")

    # ==========================================================================
    # SETTINGS
    # ==========================================================================
    def _set_theme_by_name(self, name: str):
        self._is_dark = (name == "Dark")
        self._apply_theme()
        self._save_user_data()   # persist immediately

    def _save_settings(self):
        self._settings.set("volume",self.set_vol.value())
        self._settings.set("crossfade_sec",float(self.set_cf.value()))
        self._settings.set("replaygain_enabled",self.set_rg.isChecked())
        self._settings.set("audio_backend",self.set_backend.currentText())
        self._settings.set("watch_folders",self.set_watch.isChecked())
        self._settings.set("auto_scan_on_start",self.set_autoscan.isChecked())
        self._settings.set("cache_album_art",self.set_art.isChecked())
        self._settings.set("lastfm_enabled",self.set_lfm.isChecked())
        self._settings.set("lastfm_username",self.set_lfm_user.text())
        self._settings.set("lastfm_api_key",self.set_lfm_key.text())
        self._settings.set("lyrics_auto_fetch",self.set_lyr.isChecked())
        self._settings.set("minimize_to_tray",self.set_mintray.isChecked())
        self._settings.save()
        self._engine.volume=self.set_vol.value(); self.vol_sl.setValue(self.set_vol.value())
        self._sb.showMessage("Settings saved successfully")
        QMessageBox.information(self,"Saved","Settings saved. Some changes take effect on next launch.")

    # ==========================================================================
    # STATS
    # ==========================================================================
    # ==========================================================================
    # UPDATE CHECKER
    # ==========================================================================
    def _check_for_update(self):
        """Check GitHub releases API in a background thread — never blocks the UI."""
        CURRENT = "2.0.0"
        REPO    = "Aubreykuseli/aurora-audio-player"   # adjust if repo name differs
        API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"

        if not hasattr(self, "_lbl_update_status"):
            return

        self._btn_check_update.setEnabled(False)
        self._btn_check_update.setText("Checking…")
        self._lbl_update_status.setText("Contacting GitHub…")

        def _fetch():
            import urllib.request, json as _json
            try:
                req = urllib.request.Request(
                    API_URL,
                    headers={"Accept": "application/vnd.github+json",
                             "User-Agent": "AuroraAudioPlayer/2.0.0"},
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = _json.loads(resp.read().decode())
                tag = data.get("tag_name", "").lstrip("v")
                url = data.get("html_url", "https://github.com/" + REPO + "/releases")
                _on_result(tag, url, None)
            except Exception as exc:
                _on_result(None, None, str(exc))

        def _on_result(tag, url, err):
            # Must marshal back to main thread via QTimer
            def _apply():
                self._btn_check_update.setEnabled(True)
                self._btn_check_update.setText("Check for Update")
                if err:
                    self._lbl_update_status.setText(
                        f"Could not reach GitHub: {err}")
                    self._lbl_update_status.setStyleSheet(
                        "font-size:12px;color:#F59E0B;background:transparent;")
                elif tag and self._version_newer(tag, CURRENT):
                    self._lbl_update_status.setText(
                        f"✦  Version {tag} is available!  "
                        f'<a href="{url}" style="color:#20B2AA;">Download</a>')
                    self._lbl_update_status.setOpenExternalLinks(True)
                    self._lbl_update_status.setTextFormat(Qt.TextFormat.RichText)
                    self._lbl_update_status.setStyleSheet(
                        "font-size:12px;color:#34D399;background:transparent;")
                else:
                    self._lbl_update_status.setText(
                        f"✓  You're up to date  (v{CURRENT})")
                    self._lbl_update_status.setStyleSheet(
                        "font-size:12px;color:#20B2AA;background:transparent;")
            QTimer.singleShot(0, _apply)

        threading.Thread(target=_fetch, daemon=True).start()

    @staticmethod
    def _version_newer(remote: str, local: str) -> bool:
        """Return True if remote version string is strictly newer than local."""
        def _parts(v):
            try:
                return tuple(int(x) for x in v.strip().split("."))
            except ValueError:
                return (0,)
        return _parts(remote) > _parts(local)

    def _update_stats(self):
        n=len(self._tracks); self.lbl_cnt.setText(f"{n} track{'s' if n!=1 else ''}")
        total=sum(t.duration for t in self._tracks)
        h,rem=divmod(int(total),3600); m=rem//60
        self.lbl_qt.setText(f"{h}h {m}m" if h else f"{m}m" if m else "")
        self.st_tracks.setText(str(n))
        self.st_dur.setText(f"{h}h" if h else f"{m}m" if m else "0m")
        fmts={t.format for t in self._tracks if t.format}
        self.st_fmt.setText(", ".join(sorted(fmts)) or "—")
        self.st_plays.setText(str(sum(self._play_counts.values())))

    # ==========================================================================
    # PERSIST USER DATA
    # ==========================================================================
    def _save_user_data(self):
        try:
            data_dir=Path.home()/".aurora"; data_dir.mkdir(exist_ok=True)
            data={"liked":list(self._liked),"playlists":self._playlists,
                  "radio_custom":[s for s in self._radio_stations[len(BUILTIN_STATIONS):]],
                  "play_counts":self._play_counts,
                  "podcasts":self._podcasts,
                  "theme": "dark" if self._is_dark else "light"}
            tmp = data_dir/"userdata.json.tmp"
            tmp.write_text(json.dumps(data,indent=2),encoding="utf-8")
            tmp.replace(data_dir/"userdata.json")   # atomic rename
        except Exception as e:
            log.warning("Could not save user data: %s", e)

    def _load_user_data(self):
        p=Path.home()/".aurora"/"userdata.json"
        if not p.exists(): self._podcasts={}; return
        try:
            d=json.loads(p.read_text(encoding="utf-8"))
            self._liked=set(d.get("liked",[]))
            self._playlists=d.get("playlists",{})
            self._play_counts=d.get("play_counts",{})
            for name in self._playlists: self.pl_list.addItem(name)
            custom=d.get("radio_custom",[])
            self._radio_stations=list(BUILTIN_STATIONS)+custom; self._populate_radio_table()
            self._podcasts=d.get("podcasts",{})
            for name in self._podcasts: self.pod_list.addItem(name)
            saved_theme = d.get("theme", "dark")
            self._is_dark = (saved_theme == "dark")
            self._apply_theme()
            if hasattr(self, "set_theme_combo"):
                self.set_theme_combo.blockSignals(True)
                self.set_theme_combo.setCurrentText("Dark" if self._is_dark else "Light")
                self.set_theme_combo.blockSignals(False)
        except Exception as e:
            log.warning("Could not load user data: %s",e); self._podcasts={}

    # ==========================================================================
    # CLOSE
    # ==========================================================================
    def closeEvent(self,event):
        self._pos_timer.stop()
        self._lib_search_timer.stop()
        if self._mini_player:
            self._mini_player.close()
        self._engine.shutdown()
        self._settings.save()
        self._save_user_data()
        if self._scanner: self._scanner.cancel()
        if self._scan_thread: self._scan_thread.quit(); self._scan_thread.wait(2000)
        super().closeEvent(event)