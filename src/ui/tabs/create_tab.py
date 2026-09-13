import os
import shutil
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QMessageBox
)
from PySide6.QtCore import Qt, QUrl, Slot, QTimer, QRectF
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage, QWebEngineDownloadRequest
from PySide6.QtGui import QColor, QDesktopServices, QPainterPath, QRegion

from src.core.config_manager import ConfigManager
from src.ui.styles import ThemeColors
from src.utils.translations import translator


class CreateTab(QWidget):
    """
    Tab embedding StarChar.app for in-app character creation and customization.
    Implements Lazy Loading to prevent loading Chromium/WebEngine into memory until
    the user actually opens this tab, saving ~300-500MB of RAM at application launch.
    """
    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        
        # Determine theme for initial load
        self.is_dark = (self.config_manager.config.get("theme", "dark") == "dark")
        self.theme_colors = ThemeColors(self.is_dark)

        # Lazy loading state
        self.webview = None
        self.profile = None
        self._is_loaded = False

        self.setup_ui()

    def tr(self, key, **kwargs):
        return translator.get(key, **kwargs)

    def setup_ui(self):
        c = self.theme_colors
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setSpacing(0)
        self.main_layout.setContentsMargins(15, 15, 15, 15)

        # Placeholder while WebEngine is not loaded yet
        self.placeholder = QFrame()
        self.placeholder.setObjectName("CreatePlaceholder")
        self._apply_placeholder_style()

        placeholder_layout = QVBoxLayout(self.placeholder)
        placeholder_layout.setAlignment(Qt.AlignCenter)
        placeholder_layout.setSpacing(16)

        lbl_icon = QLabel("🧬")
        lbl_icon.setStyleSheet("font-size: 54px;")
        lbl_icon.setAlignment(Qt.AlignCenter)

        lbl_title = QLabel("StarChar.app Character Creator")
        lbl_title.setStyleSheet("font-size: 20px; font-weight: bold; color: #38bdf8;")
        lbl_title.setAlignment(Qt.AlignCenter)

        lbl_desc = QLabel(self.tr("create_placeholder_desc", default="Accede al diseñador de ADN de Star Citizen en tiempo real."))
        lbl_desc.setStyleSheet("font-size: 13px; color: #94a3b8;")
        lbl_desc.setAlignment(Qt.AlignCenter)

        self.btn_load = QPushButton("🚀 " + self.tr("btn_launch_creator", default="Abrir Editor StarChar"))
        self.btn_load.setCursor(Qt.PointingHandCursor)
        self.btn_load.setMinimumHeight(44)
        self.btn_load.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: white;
                font-weight: bold;
                font-size: 14px;
                border-radius: 8px;
                padding: 8px 24px;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
        """)
        self.btn_load.clicked.connect(self.ensure_loaded)

        placeholder_layout.addWidget(lbl_icon)
        placeholder_layout.addWidget(lbl_title)
        placeholder_layout.addWidget(lbl_desc)
        placeholder_layout.addWidget(self.btn_load)

        self.main_layout.addWidget(self.placeholder)

    def _apply_placeholder_style(self):
        c = self.theme_colors
        if hasattr(self, 'placeholder') and self.placeholder:
            self.placeholder.setStyleSheet(f"""
                QFrame#CreatePlaceholder {{
                    background-color: {c.bg_secondary};
                    border: 1px solid {c.border};
                    border-radius: 16px;
                }}
            """)

    def showEvent(self, event):
        """Automatically trigger lazy load when user switches to this tab."""
        super().showEvent(event)
        if not self._is_loaded:
            # Slight delay to let tab switch animation render smoothly first
            QTimer.singleShot(50, self.ensure_loaded)

    def ensure_loaded(self):
        """Initializes Chromium and loads StarChar.app only once on demand."""
        if self._is_loaded:
            return
        self._is_loaded = True

        c = self.theme_colors
        self.webview = QWebEngineView(self)

        # Configure Profile for Downloads
        self.profile = QWebEngineProfile.defaultProfile()
        self.profile.downloadRequested.connect(self.on_download_requested)

        page = QWebEnginePage(self.profile, self.webview)
        page.setBackgroundColor(QColor(c.bg_primary))

        self.webview.setPage(page)
        self.webview.setStyleSheet(f"background-color: {c.bg_primary};")
        self.webview.setUrl(QUrl("https://starchar.app/"))

        # Swap placeholder with webview
        self.placeholder.hide()
        self.main_layout.addWidget(self.webview)

        # Apply rounded corner mask
        self._update_webview_mask()

    def _update_webview_mask(self):
        if self.webview and self.webview.isVisible():
            path = QPainterPath()
            rect = QRectF(self.webview.rect())
            path.addRoundedRect(rect, 20, 20)
            region = QRegion(path.toFillPolygon().toPolygon())
            self.webview.setMask(region)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_webview_mask()

    def update_theme(self, is_dark):
        self.is_dark = is_dark
        self.theme_colors = ThemeColors(is_dark)
        self._apply_placeholder_style()

        if self.webview and self.webview.page():
            bg = QColor(self.theme_colors.bg_primary)
            self.webview.page().setBackgroundColor(bg)
            self.webview.setStyleSheet(f"background-color: {self.theme_colors.bg_primary};")

    @Slot(QWebEngineDownloadRequest)
    def on_download_requested(self, download_item: QWebEngineDownloadRequest):
        """
        Intercepts downloads from the webview.
        If it's a .chf, saves it directly to the SC CustomCharacters folder.
        """
        target_dir = self.config_manager.get_game_path()
        original_name = download_item.downloadFileName()

        if not os.path.exists(target_dir):
            if not self.config_manager.validate_path():
                download_item.accept()
                return

        is_chf = original_name.lower().endswith('.chf')

        if is_chf:
            target_path = os.path.join(target_dir, original_name)

            if os.path.exists(target_path):
                reply = QMessageBox.question(
                    self,
                    self.tr("duplicate_file"),
                    self.tr("duplicate_msg", name=original_name),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
                )

                if reply == QMessageBox.StandardButton.Yes:
                    try:
                        os.remove(target_path)
                    except Exception as e:
                        print(f"Failed to remove existing file: {e}")
                elif reply == QMessageBox.StandardButton.No:
                    base, ext = os.path.splitext(original_name)
                    counter = 1
                    while os.path.exists(target_path):
                        target_path = os.path.join(target_dir, f"{base}_{counter}{ext}")
                        counter += 1
                else:
                    download_item.cancel()
                    return

            download_item.setDownloadDirectory(os.path.dirname(target_path))
            download_item.setDownloadFileName(os.path.basename(target_path))
            download_item.finished.connect(lambda: self.on_download_finished(target_path))
            download_item.accept()
        else:
            download_item.accept()

    def on_download_finished(self, path):
        if self.parent() and hasattr(self.parent(), 'show_toast'):
            self.parent().show_toast(self.tr("success"), f"{self.tr('msg_saved')}: {os.path.basename(path)}")
        else:
            QMessageBox.information(self, self.tr("success"), f"{self.tr('msg_saved')}\n{path}")

    def open_install_folder(self):
        path = self.config_manager.get_game_path()
        if os.path.exists(path):
            os.startfile(path)
        else:
            QMessageBox.warning(self, self.tr("error"), self.tr("path_not_found"))
