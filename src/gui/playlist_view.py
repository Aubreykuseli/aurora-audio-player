# -*- coding: utf-8 -*-
"""Playlist view  -  drag-and-drop QTableView backed by a custom model."""

from __future__ import annotations

import logging
from typing import Optional

from PyQt6.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, QMimeData,
    pyqtSignal, QTimer,
)
from PyQt6.QtGui import QColor, QFont, QBrush
from PyQt6.QtWidgets import (
    QTableView, QHeaderView, QAbstractItemView, QMenu, QWidget,
)

from src.core.playlist_manager import PlaylistManager, Track

log = logging.getLogger(__name__)

COLUMNS = ["#", "Title", "Artist", "Album", "Duration", "Format"]
COL_NUM, COL_TITLE, COL_ARTIST, COL_ALBUM, COL_DUR, COL_FMT = range(6)


class PlaylistModel(QAbstractTableModel):
    """Qt model for the playlist table."""

    def __init__(self, playlist: PlaylistManager, parent=None) -> None:
        super().__init__(parent)
        self._playlist = playlist
        self._tracks: list[Track] = []
        self._current_idx: int = -1

    def refresh(self) -> None:
        self.beginResetModel()
        self._tracks = self._playlist.display_tracks()
        self._current_idx = self._playlist.current_index
        self.endResetModel()

    def set_current(self, idx: int) -> None:
        old = self._current_idx
        self._current_idx = idx
        if old >= 0:
            self.dataChanged.emit(
                self.index(old, 0), self.index(old, len(COLUMNS) - 1)
            )
        if idx >= 0:
            self.dataChanged.emit(
                self.index(idx, 0), self.index(idx, len(COLUMNS) - 1)
            )

    # ------------------------------------------------------------------
    # QAbstractTableModel interface
    # ------------------------------------------------------------------

    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self._tracks)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(COLUMNS)

    def headerData(self, section: int, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return COLUMNS[section]
            return str(section + 1)
        return None

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row, col = index.row(), index.column()
        if row >= len(self._tracks):
            return None
        track = self._tracks[row]
        is_current = row == self._current_idx

        if role == Qt.ItemDataRole.DisplayRole:
            if col == COL_NUM:
                return ">" if is_current else str(row + 1)
            if col == COL_TITLE:
                return track.title or track.path.stem
            if col == COL_ARTIST:
                return track.artist
            if col == COL_ALBUM:
                return track.album
            if col == COL_DUR:
                return _fmt_dur(track.duration)
            if col == COL_FMT:
                return track.format

        if role == Qt.ItemDataRole.ForegroundRole:
            if is_current:
                return QBrush(QColor("#a594ff"))
            if col in (COL_ARTIST, COL_ALBUM):
                return QBrush(QColor("#9994cc"))
            if col == COL_NUM:
                return QBrush(QColor("#5552a0"))

        if role == Qt.ItemDataRole.FontRole:
            font = QFont()
            if is_current:
                font.setBold(True)
            if col in (COL_NUM, COL_DUR, COL_FMT):
                font.setFamily("monospace")
                font.setPointSize(10)
            return font

        if role == Qt.ItemDataRole.UserRole:
            return track

        return None

    def flags(self, index: QModelIndex):
        default = super().flags(index)
        return default | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled

    def supportedDropActions(self):
        return Qt.DropAction.MoveAction

    def mimeTypes(self) -> list[str]:
        return ["application/aurora-playlist-row"]

    def mimeData(self, indexes) -> QMimeData:
        rows = sorted({i.row() for i in indexes})
        mime = QMimeData()
        mime.setData("application/aurora-playlist-row",
                     ",".join(str(r) for r in rows).encode())
        return mime

    def dropMimeData(self, data, action, row, col, parent) -> bool:
        if not data.hasFormat("application/aurora-playlist-row"):
            return False
        src_rows = [int(r) for r in
                    data.data("application/aurora-playlist-row").data().decode().split(",")]
        dest = row if row >= 0 else self.rowCount()
        for i, src_row in enumerate(src_rows):
            self._playlist.move(src_row, dest + i)
        self.refresh()
        return True


class PlaylistView(QTableView):
    """Table view for the playlist with context menu."""

    track_activated = pyqtSignal(int)   # row index
    remove_requested = pyqtSignal(int)

    def __init__(self, playlist: PlaylistManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._playlist = playlist
        self._model = PlaylistModel(playlist)

        self.setModel(self._model)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setAlternatingRowColors(False)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.setWordWrap(False)

        # Column widths
        hdr = self.horizontalHeader()
        hdr.setSectionResizeMode(COL_NUM, QHeaderView.ResizeMode.Fixed)
        hdr.resizeSection(COL_NUM, 30)
        hdr.setSectionResizeMode(COL_TITLE, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(COL_ARTIST, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(COL_ALBUM, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(COL_DUR, QHeaderView.ResizeMode.Fixed)
        hdr.resizeSection(COL_DUR, 52)
        hdr.setSectionResizeMode(COL_FMT, QHeaderView.ResizeMode.Fixed)
        hdr.resizeSection(COL_FMT, 46)

        self.doubleClicked.connect(self._on_double_click)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        # Row height
        self.verticalHeader().setDefaultSectionSize(36)

    def refresh(self) -> None:
        self._model.refresh()

    def set_current_track(self, idx: int) -> None:
        self._model.set_current(idx)
        if 0 <= idx < self._model.rowCount():
            self.scrollTo(self._model.index(idx, 0))

    def _on_double_click(self, index: QModelIndex) -> None:
        self.track_activated.emit(index.row())

    def _show_context_menu(self, pos) -> None:
        index = self.indexAt(pos)
        if not index.isValid():
            return
        row = index.row()
        menu = QMenu(self)
        play_action = menu.addAction("Play")
        remove_action = menu.addAction("Remove from playlist")
        menu.addSeparator()
        info_action = menu.addAction("Track info...")
        action = menu.exec(self.viewport().mapToGlobal(pos))
        if action == play_action:
            self.track_activated.emit(row)
        elif action == remove_action:
            self._playlist.remove(row)
            self._model.refresh()
            self.remove_requested.emit(row)
        elif action == info_action:
            track = self._model.data(index, Qt.ItemDataRole.UserRole)
            if track:
                self._show_track_info(track)

    def _show_track_info(self, track: Track) -> None:
        from PyQt6.QtWidgets import QDialog, QFormLayout, QLabel, QDialogButtonBox
        dlg = QDialog(self)
        dlg.setWindowTitle("Track Info")
        layout = QFormLayout(dlg)
        fields = [
            ("Title", track.title),
            ("Artist", track.artist),
            ("Album", track.album),
            ("Duration", _fmt_dur(track.duration)),
            ("Format", track.format),
            ("Bitrate", f"{track.bitrate} kbps" if track.bitrate else " - "),
            ("Sample rate", f"{track.sample_rate} Hz"),
            ("Bit depth", f"{track.bit_depth}-bit"),
            ("ReplayGain", f"{track.replay_gain:+.1f} dB"),
            ("Path", str(track.path)),
        ]
        for label, value in fields:
            layout.addRow(f"{label}:", QLabel(str(value)))
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        bb.accepted.connect(dlg.accept)
        layout.addRow(bb)
        dlg.exec()


def _fmt_dur(seconds: float) -> str:
    s = max(0, int(seconds))
    m, s = divmod(s, 60)
    return f"{m}:{s:02d}"
