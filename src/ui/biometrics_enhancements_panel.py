import os
from pathlib import Path
from typing import Optional, List

from PySide6.QtWidgets import (
    QWidget, QFrame, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QComboBox, QMessageBox, QFileDialog, QDialog,
    QTableWidget, QTableWidgetItem, QHeaderView, QTextEdit
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont

from src.core.chf_inspector import ChfInspector, ChfMetadata
from src.core.env_sync import EnvironmentSynchronizer, SyncReport
from src.core.fleet_collections import FleetCollectionsManager
from src.utils.translations import translator


class ChfInspectionDialog(QDialog):
    """Sci-Fi binary analysis dialog for .chf character presets."""

    def __init__(self, metadata: ChfMetadata, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"DNA & Binary Analysis — {metadata.filename}")
        self.resize(620, 420)
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                border: 1px solid #334155;
            }
            QLabel {
                color: #94a3b8;
                font-family: 'Segoe UI', Consolas, sans-serif;
            }
            QLabel#ValueLabel {
                color: #f8fafc;
                font-weight: bold;
            }
            QLabel#ValidStatus {
                color: #10b981;
                font-weight: bold;
                font-size: 14px;
            }
            QLabel#InvalidStatus {
                color: #ef4444;
                font-weight: bold;
                font-size: 14px;
            }
            QTextEdit {
                background-color: #1e293b;
                color: #38bdf8;
                border: 1px solid #334155;
                border-radius: 4px;
                font-family: 'Consolas', monospace;
                font-size: 12px;
            }
            QPushButton {
                background-color: #334155;
                color: #f8fafc;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #475569;
                border-color: #06b6d4;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # Header
        header = QLabel("🧬 CHF BINARY INTEGRITY INSPECTOR")
        header.setStyleSheet("color: #06b6d4; font-size: 15px; font-weight: bold; letter-spacing: 1px;")
        layout.addWidget(header)

        # Grid of metadata
        from PySide6.QtWidgets import QGridLayout
        grid = QGridLayout()
        grid.setSpacing(8)

        grid.addWidget(QLabel("File Name:"), 0, 0)
        lbl_name = QLabel(metadata.filename)
        lbl_name.setObjectName("ValueLabel")
        grid.addWidget(lbl_name, 0, 1)

        grid.addWidget(QLabel("File Size:"), 1, 0)
        standard_note = " (Standard SC Preset)" if metadata.file_size == 4096 else ""
        lbl_size = QLabel(f"{metadata.file_size:,} Bytes{standard_note}")
        lbl_size.setObjectName("ValueLabel")
        grid.addWidget(lbl_size, 1, 1)

        grid.addWidget(QLabel("Integrity Status:"), 2, 0)
        if metadata.is_valid:
            lbl_status = QLabel("✔ VALID BINARY CHARACTER PRESET")
            lbl_status.setObjectName("ValidStatus")
        else:
            lbl_status = QLabel(f"✖ CORRUPT / INVALID ({metadata.validation_error})")
            lbl_status.setObjectName("InvalidStatus")
        grid.addWidget(lbl_status, 2, 1)

        layout.addLayout(grid)

        # SHA-256
        layout.addWidget(QLabel("SHA-256 Fingerprint:"))
        txt_sha = QTextEdit()
        txt_sha.setReadOnly(True)
        txt_sha.setFixedHeight(48)
        txt_sha.setText(metadata.sha256 or "N/A")
        layout.addWidget(txt_sha)

        # First 16 Bytes (Magic Hex)
        layout.addWidget(QLabel("Header Magic Hex (First 16 Bytes):"))
        txt_hex = QTextEdit()
        txt_hex.setReadOnly(True)
        txt_hex.setFixedHeight(48)
        # Format with spaces between byte pairs
        raw_hex = metadata.header_hex
        formatted_hex = " ".join(raw_hex[i:i+2] for i in range(0, len(raw_hex), 2)) if raw_hex else "N/A"
        txt_hex.setText(formatted_hex)
        layout.addWidget(txt_hex)

        # Close button
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close, 0, Qt.AlignRight)


class DuplicatesDialog(QDialog):
    """Dialog displaying detected binary duplicate characters."""

    def __init__(self, duplicates: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Duplicate Character Presets Detected")
        self.resize(700, 450)
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                border: 1px solid #334155;
            }
            QLabel {
                color: #94a3b8;
            }
            QTableWidget {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                gridline-color: #334155;
                selection-background-color: #0284c7;
            }
            QHeaderView::section {
                background-color: #334155;
                color: #f8fafc;
                padding: 6px;
                border: 1px solid #1e293b;
                font-weight: bold;
            }
            QPushButton {
                background-color: #334155;
                color: #f8fafc;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #475569;
                border-color: #38bdf8;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        header = QLabel(f"🔍 IDENTIFIED {len(duplicates)} BINARY DUPLICATE GROUP(S)")
        header.setStyleSheet("color: #f59e0b; font-size: 15px; font-weight: bold;")
        layout.addWidget(header)

        desc = QLabel("These files have identical SHA-256 binary content even if their filenames differ:")
        layout.addWidget(desc)

        table = QTableWidget()
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["SHA-256 (Prefix)", "File Name", "Full Path"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)

        row_count = sum(len(paths) for paths in duplicates.values())
        table.setRowCount(row_count)

        current_row = 0
        for sha, paths in duplicates.items():
            short_sha = sha[:12] + "..."
            for p in paths:
                table.setItem(current_row, 0, QTableWidgetItem(short_sha))
                table.setItem(current_row, 1, QTableWidgetItem(p.name))
                table.setItem(current_row, 2, QTableWidgetItem(str(p)))
                current_row += 1

        layout.addWidget(table)

        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close, 0, Qt.AlignRight)


class SyncSummaryDialog(QDialog):
    """Dialog displaying the results of an environment synchronization."""

    def __init__(self, report: SyncReport, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Environment Synchronization Summary")
        self.resize(600, 380)
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                border: 1px solid #334155;
            }
            QTextEdit {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                font-family: 'Consolas', monospace;
                font-size: 12px;
            }
            QPushButton {
                background-color: #0284c7;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel(f"⚡ LIVE ➔ {', '.join(report.target_envs) or 'None'}")
        title.setStyleSheet("color: #38bdf8; font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        summary_lbl = QLabel(
            f"✔ Copied: {report.total_copied} file(s)  |  "
            f"⏭ Skipped (Already Identical): {report.total_skipped} file(s)"
        )
        summary_lbl.setStyleSheet("color: #10b981; font-weight: bold; font-size: 13px;")
        layout.addWidget(summary_lbl)

        txt = QTextEdit()
        txt.setReadOnly(True)
        lines = []
        if report.copied_files:
            lines.append("=== COPIED FILES ===")
            for filename, env in report.copied_files:
                lines.append(f"  + {filename} ➔ {env}")
            lines.append("")

        if report.skipped_files:
            lines.append("=== SKIPPED FILES (IDENTICAL SHA-256) ===")
            for filename, env in report.skipped_files:
                lines.append(f"  = {filename} (in {env})")
            lines.append("")

        if report.errors:
            lines.append("=== ERRORS ===")
            for err in report.errors:
                lines.append(f"  ✖ {err}")

        txt.setText("\n".join(lines))
        layout.addWidget(txt)

        btn_ok = QPushButton("Aceptar")
        btn_ok.clicked.connect(self.accept)
        layout.addWidget(btn_ok, 0, Qt.AlignRight)


class BiometricsEnhancementsPanel(QFrame):
    """
    Sci-Fi BioMetrics Enhancements Panel:
    - Live Radar Indicator (real-time monitoring of game saves)
    - Sync LIVE ➔ PTU / EPTU with SHA-256 deduplication
    - Detect Duplicates button
    - Inspect .CHF binary integrity button
    - Combined filtering: Favorites toggle + Archetype Tag selector
    """
    filter_changed = Signal(bool, str)  # (only_favorites: bool, required_tag: str)
    refresh_requested = Signal()

    def __init__(
        self,
        config_manager,
        fleet_manager: FleetCollectionsManager,
        parent=None,
    ):
        super().__init__(parent)
        self.config_manager = config_manager
        self.fleet_manager = fleet_manager
        self.only_favorites = False
        self.selected_tag = ""

        self.setup_ui()

    def setup_ui(self):
        self.setObjectName("BiometricsEnhancementsPanel")
        self.setStyleSheet("""
            QFrame#BiometricsEnhancementsPanel {
                background-color: rgba(30, 41, 59, 0.70);
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QLabel#RadarLabel {
                color: #10b981;
                font-size: 11px;
                font-weight: bold;
                letter-spacing: 0.5px;
            }
            QPushButton#EnhancementBtn {
                background-color: #1e293b;
                color: #e2e8f0;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 5px 12px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton#EnhancementBtn:hover {
                background-color: #334155;
                border-color: #38bdf8;
                color: #ffffff;
            }
            QPushButton#SyncBtn {
                background-color: #0284c7;
                color: #ffffff;
                border: 1px solid #38bdf8;
                border-radius: 4px;
                padding: 5px 14px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton#SyncBtn:hover {
                background-color: #0369a1;
            }
            QPushButton#FavToggleBtn {
                background-color: #1e293b;
                color: #94a3b8;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 5px 12px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton#FavToggleBtn[active="true"] {
                background-color: #854d0e;
                color: #fef08a;
                border-color: #facc15;
            }
            QComboBox#TagFilterCombo {
                background-color: #1e293b;
                color: #e2e8f0;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 4px 10px;
                font-size: 12px;
                min-width: 140px;
            }
            QComboBox#TagFilterCombo:hover {
                border-color: #38bdf8;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        # 1. Live Radar Indicator
        self.lbl_radar = QLabel("● RADAR: LIVE ACTIVE")
        self.lbl_radar.setObjectName("RadarLabel")
        self.lbl_radar.setToolTip("LiveCharacterWatcher is monitoring Star Citizen custom characters directory")
        layout.addWidget(self.lbl_radar)

        # Vertical separator
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.VLine)
        sep1.setStyleSheet("color: #334155;")
        layout.addWidget(sep1)

        # 2. Sync LIVE ➔ PTU / EPTU Button
        self.btn_sync = QPushButton("⚡ Sync LIVE ➔ PTU")
        self.btn_sync.setObjectName("SyncBtn")
        self.btn_sync.setToolTip("Synchronize valid .chf files from LIVE to PTU/EPTU without duplicate writes")
        self.btn_sync.clicked.connect(self.run_env_sync)
        layout.addWidget(self.btn_sync)

        # 3. Detect Duplicates Button
        self.btn_dupes = QPushButton("🔍 Duplicados")
        self.btn_dupes.setObjectName("EnhancementBtn")
        self.btn_dupes.setToolTip("Scan local presets for binary duplicate files (identical SHA-256)")
        self.btn_dupes.clicked.connect(self.detect_duplicates)
        layout.addWidget(self.btn_dupes)

        # 4. Inspect CHF Button
        self.btn_inspect = QPushButton("🧬 Inspeccionar")
        self.btn_inspect.setObjectName("EnhancementBtn")
        self.btn_inspect.setToolTip("Inspect binary headers, file size, SHA-256 fingerprint, and integrity")
        self.btn_inspect.clicked.connect(self.inspect_chf)
        layout.addWidget(self.btn_inspect)

        # Spacer
        layout.addStretch()

        # 5. Favorite Filter Toggle
        self.btn_fav_filter = QPushButton("★ Favoritos")
        self.btn_fav_filter.setObjectName("FavToggleBtn")
        self.btn_fav_filter.setProperty("active", "false")
        self.btn_fav_filter.setCheckable(True)
        self.btn_fav_filter.setToolTip("Filter grid to display only favorite characters")
        self.btn_fav_filter.toggled.connect(self._on_fav_toggled)
        layout.addWidget(self.btn_fav_filter)

        # 6. Tag Archetype Filter Combo
        self.combo_tags = QComboBox()
        self.combo_tags.setObjectName("TagFilterCombo")
        self.combo_tags.setToolTip("Filter by archetype tag (e.g. UEE, Pirata, Médico, Industrial)")
        self.refresh_tags()
        self.combo_tags.currentIndexChanged.connect(self._on_tag_selected)
        layout.addWidget(self.combo_tags)

    def set_radar_status(self, is_active: bool, message: str):
        """Updates the radar indicator status text and color."""
        self.lbl_radar.setText(f"● {message.upper()}")
        if is_active:
            self.lbl_radar.setStyleSheet("color: #10b981; font-size: 11px; font-weight: bold;")
        else:
            self.lbl_radar.setStyleSheet("color: #ef4444; font-size: 11px; font-weight: bold;")

    def refresh_tags(self):
        """Populates the tags combo box with all known archetype tags."""
        current = self.combo_tags.currentText()
        self.combo_tags.blockSignals(True)
        self.combo_tags.clear()
        self.combo_tags.addItem("🏷️ Todas las Etiquetas")

        tags = self.fleet_manager.get_all_tags()
        for t in tags:
            self.combo_tags.addItem(t)

        idx = self.combo_tags.findText(current)
        if idx >= 0:
            self.combo_tags.setCurrentIndex(idx)
        else:
            self.combo_tags.setCurrentIndex(0)
            self.selected_tag = ""

        self.combo_tags.blockSignals(False)

    def _on_fav_toggled(self, checked: bool):
        self.only_favorites = checked
        self.btn_fav_filter.setProperty("active", "true" if checked else "false")
        self.btn_fav_filter.style().unpolish(self.btn_fav_filter)
        self.btn_fav_filter.style().polish(self.btn_fav_filter)
        self.filter_changed.emit(self.only_favorites, self.selected_tag)

    def _on_tag_selected(self, index: int):
        if index <= 0:
            self.selected_tag = ""
        else:
            self.selected_tag = self.combo_tags.currentText()
        self.filter_changed.emit(self.only_favorites, self.selected_tag)

    def run_env_sync(self):
        """Runs the EnvironmentSynchronizer and presents the result dialog."""
        sync = EnvironmentSynchronizer(config_manager=self.config_manager)
        envs = sync.detect_environments()
        if len(envs) <= 1:
            QMessageBox.information(
                self,
                "Sincronización de Entornos",
                "No se detectaron entornos alternativos de Star Citizen (PTU, EPTU, EVO) en la ruta configurada.",
            )
            return

        report = sync.sync_environments(source_env="LIVE")
        dlg = SyncSummaryDialog(report, self)
        dlg.exec()
        self.refresh_requested.emit()

    def detect_duplicates(self):
        """Runs ChfInspector duplicate search on the active CustomCharacters folder."""
        game_path = self.config_manager.get_game_path()
        dupes = ChfInspector.find_duplicates(game_path)
        if not dupes:
            QMessageBox.information(
                self,
                "Detección de Duplicados",
                "✔ ¡Excelente! Todos los archivos .chf locales poseen firmas binarias únicas.",
            )
        else:
            dlg = DuplicatesDialog(dupes, self)
            dlg.exec()

    def inspect_chf(self, file_path: Optional[str] = None):
        """Prompts to inspect a .chf file and displays full binary metadata."""
        if not file_path:
            initial_dir = self.config_manager.get_game_path()
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Seleccionar archivo .chf para inspección",
                initial_dir,
                "Star Citizen Character (*.chf)",
            )

        if file_path:
            meta = ChfInspector.inspect(file_path)
            dlg = ChfInspectionDialog(meta, self)
            dlg.exec()
