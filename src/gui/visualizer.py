# -*- coding: utf-8 -*-
"""Audio visualizer widget  -  spectrum analyzer and waveform display using PyQt6."""

from __future__ import annotations

import logging
import math
from typing import Optional

import numpy as np
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient, QPainterPath
from PyQt6.QtWidgets import QWidget

log = logging.getLogger(__name__)

# Color constants
ACCENT = QColor(124, 108, 255)
ACCENT2 = QColor(165, 148, 255)
BG = QColor(26, 26, 38)
GRID = QColor(42, 40, 64, 80)
PEAK = QColor(255, 95, 126)


class SpectrumWidget(QWidget):
    """Real-time spectrum analyzer.

    Feed PCM data via `push_samples()`. In absence of real data,
    animates a placeholder waveform.
    """

    def __init__(self, parent: Optional[QWidget] = None, bands: int = 64) -> None:
        super().__init__(parent)
        self._bands = bands
        self._magnitudes = np.zeros(bands, dtype=float)
        self._peaks = np.zeros(bands, dtype=float)
        self._peak_hold_frames = np.zeros(bands, dtype=int)
        self._peak_decay = 0.02
        self._peak_hold = 30      # frames
        self._smooth = 0.25
        self._mode = "bars"       # "bars" | "line" | "circle"
        self._placeholder_phase = 0.0

        self.setMinimumHeight(80)
        self.setMinimumWidth(200)

        self._timer = QTimer(self)
        self._timer.setInterval(33)        # ~30 fps
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def push_samples(self, pcm: np.ndarray, sample_rate: int = 44100) -> None:
        """Analyse a chunk of PCM audio and update the display."""
        if len(pcm) == 0:
            return
        # If stereo, mix to mono
        if pcm.ndim > 1:
            pcm = pcm.mean(axis=1)

        # FFT
        window = np.hanning(len(pcm))
        spectrum = np.abs(np.fft.rfft(pcm * window))
        spectrum = 20 * np.log10(np.maximum(spectrum, 1e-10)) + 80  # dBFS shift

        # Resample to self._bands logarithmically
        freqs = np.fft.rfftfreq(len(pcm), 1.0 / sample_rate)
        log_bands = np.logspace(np.log10(20), np.log10(20000), self._bands + 1)
        band_mags = np.zeros(self._bands)
        for i in range(self._bands):
            mask = (freqs >= log_bands[i]) & (freqs < log_bands[i + 1])
            if mask.any():
                band_mags[i] = spectrum[mask].max()

        # Normalise to 0-1
        band_mags = np.clip(band_mags / 80.0, 0, 1)

        # Smooth
        self._magnitudes = self._magnitudes * (1 - self._smooth) + band_mags * self._smooth

    def set_mode(self, mode: str) -> None:
        """Set visualizer mode: 'bars', 'line', or 'circle'."""
        if mode in ("bars", "line", "circle"):
            self._mode = mode
            self.update()

    @property
    def mode(self) -> str:
        return self._mode

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _tick(self) -> None:
        """Per-frame update: placeholder animation and peak decay."""
        # Placeholder animation when no real data
        if self._magnitudes.max() < 0.01:
            self._placeholder_phase += 0.05
            for i in range(self._bands):
                v = (math.sin(self._placeholder_phase + i * 0.3) * 0.3 +
                     math.sin(self._placeholder_phase * 0.5 + i * 0.15) * 0.2 +
                     0.15)
                self._magnitudes[i] = max(0.05, v)

        # Peak hold & decay
        for i in range(self._bands):
            if self._magnitudes[i] >= self._peaks[i]:
                self._peaks[i] = self._magnitudes[i]
                self._peak_hold_frames[i] = self._peak_hold
            else:
                if self._peak_hold_frames[i] > 0:
                    self._peak_hold_frames[i] -= 1
                else:
                    self._peaks[i] = max(0, self._peaks[i] - self._peak_decay)

        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # Background
        painter.fillRect(0, 0, w, h, BG)

        if self._mode == "bars":
            self._draw_bars(painter, w, h)
        elif self._mode == "line":
            self._draw_line(painter, w, h)
        elif self._mode == "circle":
            self._draw_circle(painter, w, h)

        painter.end()

    def _draw_bars(self, painter: QPainter, w: int, h: int) -> None:
        n = self._bands
        gap = max(1, w // (n * 5))
        bar_w = (w - gap * (n - 1)) / n

        for i in range(n):
            x = i * (bar_w + gap)
            mag = self._magnitudes[i]
            bar_h = max(2, mag * (h - 4))

            # Gradient bar
            grad = QLinearGradient(x, h, x, h - bar_h)
            hue = 240 - int(i / n * 60)    # purple -> blue
            grad.setColorAt(0.0, QColor.fromHsl(hue, 160, 80, 200))
            grad.setColorAt(1.0, QColor.fromHsl(hue - 30, 200, 160, 255))
            painter.fillRect(
                QRectF(x, h - bar_h, bar_w, bar_h),
                QBrush(grad)
            )

            # Peak marker
            pk_y = h - self._peaks[i] * (h - 4) - 2
            painter.setPen(QPen(PEAK, 1.5))
            painter.drawLine(QPointF(x, pk_y), QPointF(x + bar_w, pk_y))

    def _draw_line(self, painter: QPainter, w: int, h: int) -> None:
        if self._bands < 2:
            return
        path = QPainterPath()
        dx = w / (self._bands - 1)
        first = True
        for i, mag in enumerate(self._magnitudes):
            x = i * dx
            y = h - mag * (h - 4) - 2
            if first:
                path.moveTo(x, y)
                first = False
            else:
                path.lineTo(x, y)

        pen = QPen(ACCENT2, 2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        # Fill below line
        path.lineTo(w, h)
        path.lineTo(0, h)
        path.closeSubpath()
        fill_grad = QLinearGradient(0, 0, 0, h)
        fill_grad.setColorAt(0, QColor(124, 108, 255, 80))
        fill_grad.setColorAt(1, QColor(124, 108, 255, 5))
        painter.fillPath(path, QBrush(fill_grad))

    def _draw_circle(self, painter: QPainter, w: int, h: int) -> None:
        cx, cy = w / 2, h / 2
        r_inner = min(w, h) * 0.2
        r_outer_max = min(w, h) * 0.45

        for i, mag in enumerate(self._magnitudes):
            angle = (i / self._bands) * 2 * math.pi - math.pi / 2
            r = r_inner + mag * (r_outer_max - r_inner)
            x1 = cx + r_inner * math.cos(angle)
            y1 = cy + r_inner * math.sin(angle)
            x2 = cx + r * math.cos(angle)
            y2 = cy + r * math.sin(angle)
            hue = int(240 + i / self._bands * 120) % 360
            painter.setPen(QPen(QColor.fromHsl(hue, 200, 160, 200), 2))
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))


class WaveformWidget(QWidget):
    """Static waveform overview display.

    Shows the full waveform of a loaded track with a playback position cursor.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._samples: Optional[np.ndarray] = None
        self._position: float = 0.0     # 0.0 - 1.0
        self.setMinimumHeight(60)
        self.setMinimumWidth(200)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_waveform(self, samples: np.ndarray) -> None:
        """Provide downsampled amplitude data (normalised 0-1)."""
        self._samples = np.clip(np.abs(samples), 0, 1)
        self.update()

    def load_from_file(self, path, bins: int = 400) -> None:
        """Load and downsample a track's waveform in a background thread."""
        import threading

        def worker():
            try:
                import librosa  # type: ignore
                y, _ = librosa.load(str(path), sr=None, mono=True, duration=None)
                chunk = max(1, len(y) // bins)
                downsampled = np.array([
                    np.abs(y[i * chunk:(i + 1) * chunk]).max()
                    for i in range(bins)
                ])
                peak = downsampled.max()
                if peak > 0:
                    downsampled /= peak
                self.set_waveform(downsampled)
            except ImportError:
                log.debug("librosa not installed  -  waveform unavailable")
            except Exception as exc:
                log.debug("Waveform load error: %s", exc)

        threading.Thread(target=worker, daemon=True).start()

    def set_position(self, fraction: float) -> None:
        """Update the playback cursor position (0.0 - 1.0)."""
        self._position = max(0.0, min(1.0, fraction))
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            fraction = event.position().x() / self.width()
            self.set_position(fraction)
            self.position_clicked(fraction)

    def position_clicked(self, fraction: float) -> None:
        """Override or connect to respond to seek clicks."""
        pass

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        painter.fillRect(0, 0, w, h, BG)

        if self._samples is None or len(self._samples) == 0:
            # Draw placeholder sine
            painter.setPen(QPen(GRID, 1))
            path = QPainterPath()
            for x in range(w):
                y = h / 2 + math.sin(x * 0.05) * h * 0.15
                if x == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            painter.drawPath(path)
        else:
            n = len(self._samples)
            cursor_x = int(self._position * w)

            for x in range(w):
                sample_idx = int(x / w * n)
                amp = self._samples[sample_idx]
                bar_h = max(1, amp * h * 0.9)
                played = x < cursor_x
                color = QColor(124, 108, 255, 200) if played else QColor(60, 57, 104, 140)
                painter.setPen(QPen(color, 1))
                mid = h / 2
                painter.drawLine(QPointF(x, mid - bar_h / 2),
                                 QPointF(x, mid + bar_h / 2))

        # Cursor line
        cx = int(self._position * w)
        painter.setPen(QPen(ACCENT2, 2))
        painter.drawLine(cx, 0, cx, h)

        painter.end()
