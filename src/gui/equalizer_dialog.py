# -*- coding: utf-8 -*-
"""10-Band Equalizer dialog  -  PyQt6."""

from __future__ import annotations

from typing import Callable, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QSlider,
    QComboBox, QPushButton, QCheckBox, QGroupBox, QSizePolicy,
)

from src.core.equalizer import EqualizerState, BANDS, PRESETS


class EqualizerDialog(QDialog):
    """Modal equalizer panel.

    Emits `eq_changed(EqualizerState)` whenever a band or preset changes.
    """

    eq_changed = pyqtSignal(object)

    def __init__(
        self,
        eq_state: EqualizerState,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._state = EqualizerState.from_dict(eq_state.to_dict())  # working copy
        self._sliders: dict[str, QSlider] = {}
        self._labels: dict[str, QLabel] = {}
        self._updating = False

        self.setWindowTitle("Equalizer")
        self.setMinimumWidth(600)
        self.setModal(False)  # allow interaction with main window

        self._build_ui()
        self._populate()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Header row
        header = QHBoxLayout()
        self._enabled_cb = QCheckBox("Enabled")
        self._enabled_cb.setChecked(self._state.enabled)
        self._enabled_cb.toggled.connect(self._on_enabled_toggle)
        header.addWidget(self._enabled_cb)

        header.addStretch()

        preset_label = QLabel("Preset:")
        header.addWidget(preset_label)

        self._preset_combo = QComboBox()
        self._preset_combo.addItems(["Custom"] + list(PRESETS.keys()))
        self._preset_combo.setFixedWidth(140)
        self._preset_combo.currentTextChanged.connect(self._on_preset_change)
        header.addWidget(self._preset_combo)

        layout.addLayout(header)

        # Band sliders
        band_group = QGroupBox("Frequency Bands")
        band_layout = QHBoxLayout(band_group)
        band_layout.setSpacing(6)

        for band in BANDS:
            col = QVBoxLayout()
            col.setSpacing(4)
            col.setAlignment(Qt.AlignmentFlag.AlignHCenter)

            # dB readout
            val_label = QLabel("+0.0")
            val_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            val_label.setFixedWidth(40)
            val_label.setStyleSheet("font-size: 10px; font-family: monospace;")
            self._labels[band] = val_label
            col.addWidget(val_label)

            # Vertical slider (Qt only has horizontal natively; we rotate)
            slider = QSlider(Qt.Orientation.Vertical)
            slider.setRange(-120, 120)     # x10 of actual dB to get 0.1 precision
            slider.setValue(0)
            slider.setFixedHeight(140)
            slider.setFixedWidth(28)
            slider.setPageStep(10)
            slider.setTickPosition(QSlider.TickPosition.TicksBothSides)
            slider.setTickInterval(30)
            slider.valueChanged.connect(lambda v, b=band: self._on_band_change(b, v))
            self._sliders[band] = slider
            col.addWidget(slider, alignment=Qt.AlignmentFlag.AlignHCenter)

            # Frequency label
            freq_label = QLabel(band)
            freq_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            freq_label.setStyleSheet("font-size: 10px; color: #5552a0;")
            col.addWidget(freq_label)

            band_layout.addLayout(col)

        layout.addWidget(band_group)

        # Bottom buttons
        btn_row = QHBoxLayout()
        reset_btn = QPushButton("Reset")
        reset_btn.clicked.connect(self._on_reset)
        btn_row.addWidget(reset_btn)

        btn_row.addStretch()

        save_preset_btn = QPushButton("Save as Preset...")
        save_preset_btn.clicked.connect(self._on_save_preset)
        btn_row.addWidget(save_preset_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        layout.addLayout(btn_row)

    def _populate(self) -> None:
        """Populate sliders from current state."""
        self._updating = True
        for band in BANDS:
            db = self._state.bands.get(band, 0.0)
            self._sliders[band].setValue(int(db * 10))
            self._update_label(band, db)

        # Set preset combo
        preset = self._state.preset_name
        idx = self._preset_combo.findText(preset)
        if idx >= 0:
            self._preset_combo.setCurrentIndex(idx)
        else:
            self._preset_combo.setCurrentIndex(0)  # Custom
        self._updating = False

    def _update_label(self, band: str, db: float) -> None:
        sign = "+" if db >= 0 else ""
        self._labels[band].setText(f"{sign}{db:.1f}")
        color = "#a594ff" if db != 0 else "#5552a0"
        self._labels[band].setStyleSheet(f"font-size: 10px; font-family: monospace; color: {color};")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _on_band_change(self, band: str, raw_value: int) -> None:
        if self._updating:
            return
        db = raw_value / 10.0
        self._state.set_band(band, db)
        self._update_label(band, db)

        # Update preset label to "Custom" if manually adjusted
        if not self._updating:
            self._updating = True
            self._preset_combo.setCurrentText("Custom")
            self._updating = False

        self.eq_changed.emit(self._state)

    def _on_preset_change(self, name: str) -> None:
        if self._updating or name == "Custom":
            return
        if self._state.set_preset(name):
            self._populate()
            self.eq_changed.emit(self._state)

    def _on_enabled_toggle(self, enabled: bool) -> None:
        self._state.enabled = enabled
        self.eq_changed.emit(self._state)

    def _on_reset(self) -> None:
        self._state.reset()
        self._populate()
        self.eq_changed.emit(self._state)

    def _on_save_preset(self) -> None:
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Save Preset", "Preset name:")
        if ok and name.strip():
            PRESETS[name.strip()] = dict(self._state.bands)
            self._preset_combo.addItem(name.strip())
            self._preset_combo.setCurrentText(name.strip())

    # ------------------------------------------------------------------
    # Property
    # ------------------------------------------------------------------

    @property
    def state(self) -> EqualizerState:
        return self._state
