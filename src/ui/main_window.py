from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QPushButton, QLabel, QLineEdit, QScrollArea, QMessageBox, QTabWidget, QComboBox, QToolBar, QSizePolicy, QFrame, QApplication)
from PySide6.QtCore import Qt, QSize, QPoint, QRect, QThreadPool, QRunnable, Signal, QObject, Slot, QTimer, QUrl, QEvent, QSequentialAnimationGroup, QParallelAnimationGroup
from PySide6.QtGui import QPixmap, QDesktopServices, QAction, QIcon, QDragEnterEvent, QDropEvent, QPainter, QColor, QPen, QImage, QRadialGradient, QBrush, QCursor, QMouseEvent
import webbrowser
import os
import shutil
import zipfile
import random
import json
from pathlib import Path
from datetime import datetime

from src.core.config_manager import ConfigManager
from src.core.scraper import Scraper
from src.core.downloader import Downloader
from src.core.models import Character
from src.core.collection_manager import CollectionManager
from src.ui.styles import get_stylesheet, ThemeColors
from src.ui.widgets import CharacterCard, ToastNotification, setup_localized_context_menu
from src.ui.tabs.about_tab import AboutTab
from src.ui.widgets.auto_scroll_area import AutoScrollArea
from src.ui.dialogs.settings_dialog import SettingsDialog
from src.ui.widgets.flow_layout import FlowLayout
from src.utils.image_loader import ImageLoader
from src.utils.translations import translator, LANGUAGES
from src.ui.theme_manager import ThemeManager
from src.ui.anim_config import AnimConfig
from src.core.updater import UpdateManager
from src.ui.dialogs.update_dialog import UpdateDialog
from src.ui.tabs.installed_tab import InstalledTab
from src.ui.tabs.online_tab import OnlineTab
from src.core.workers import (
    InstallWorker, InstalledCharactersWorker, UpdateWorker, RandomCharactersWorker
)
from src.core.character_service import CharacterService
from src.ui.components.title_bar import TitleBar, CustomMenuBar
from src.utils.discord_manager import DiscordManager
from src.ui.dialogs.character_detail_modal import CharacterDetailModal
from src.ui.widgets.skeleton import SkeletonCard
from src.ui.widgets.drag_overlay import DragOverlay
from src.ui.tabs.create_tab import CreateTab
from src.ui.components.activity_panel import ActivityPanel
from src.core.automation_service import AutomationService
from src.ui.tabs.changelog_tab import ChangelogTab
from src.ui.components.footer_bar import FooterBar



from src.ui.components.splash_overlay import SplashOverlayWidget
from PySide6.QtWidgets import QGraphicsBlurEffect, QGraphicsOpacityEffect
from PySide6.QtCore import QPropertyAnimation, QEasingCurve, QTimer, Qt
from src.ui.components.roulette import RouletteDialog

from src.utils.sound_manager import SoundManager 




from src.ui.frameless_window import FramelessWindow
from src.ui.controllers import (
    NavigationController,
    InstallationController,
    BackupController,
    DeploymentController,
    LoadoutController,
)

class MainWindow(FramelessWindow):
    EXIT_CODE_REBOOT = 2506

    def __init__(self):
        super().__init__()
        
        self.setWindowTitle(self.tr("window_title"))
        self.resize(1280, 720)
        self.center_on_screen()
        
        # Core components
        self.config_manager = ConfigManager()
        self.collection_manager = CollectionManager(self.config_manager.config_dir)
        self.character_service = CharacterService(self.config_manager)
        self.sound_manager = SoundManager(self.config_manager, self)

        self.theme_manager = ThemeManager(self.config_manager)
        self.theme_manager.theme_changed.connect(self.apply_styles)
        
        self.scraper = Scraper()
        self.downloader = Downloader(self.config_manager)
        self.image_loader = ImageLoader()
        self.threadpool = QThreadPool()
        
        # Discord RPC
        self.discord_manager = DiscordManager(self.config_manager)
        self.discord_manager.update_presence("Iniciando BioMetrics...", "Preparando Motores")
        
        self.character_widgets = []
        self.installed_character_widgets = []
        self.current_page = 1
        self.is_loading = False
        self.pending_pages = 0
        
        # Local Pagination State
        self.display_candidates = [] # List of characters to display (filtered) (Legacy, can be removed if unused)
        
        # Prefetch logic removed in favor of threaded scraper
        self.is_checking_updates = False
        self.manual_check_pending = False
        self.update_watchdog = QTimer(self)
        self.update_watchdog.setSingleShot(True)
        self.update_watchdog.timeout.connect(self._on_update_timeout)
        
        lang = self.config_manager.config.get("language", "es")
        translator.set_language(lang)
        
        # Setup UI
        self.setup_window_base()
        self.build_ui_content()
        self.apply_styles()
        
        # Connect installed tab signals for advanced features
        self.installed_tab.custom_context_requested.connect(self.show_installed_context_menu)
        self.installed_tab.filter_collection_requested.connect(self.installed_tab.filter_by_collection) 
        self.installed_tab.model_updated.connect(self.online_tab.update_installed_registry) # NEW: Sync install status
        self.installed_tab.bulk_add_collection_clicked.connect(self.on_bulk_add_collection)
        self.installed_tab.deploy_loadout_clicked.connect(self.on_deploy_loadout)

        # Share collection manager with installed tab
        self.installed_tab.set_collection_manager(self.collection_manager)
        
        # Check config on startup
        if not self.config_manager.validate_path():
            QTimer.singleShot(500, self.open_config_dialog)
        else:
            # Postpone initial data load to allow UI to render first
            QTimer.singleShot(0, self.initial_load)
            
        # Check for updates in background
        QTimer.singleShot(2000, self.check_for_updates)
        
        # Start Live Character Watcher (Radar)
        from src.core.live_watcher import LiveCharacterWatcher
        self.live_watcher = LiveCharacterWatcher(self)
        self.live_watcher.radar_status_changed.connect(self.installed_tab.enhancements_panel.set_radar_status)
        self.live_watcher.character_created.connect(self._on_live_character_created)
        self.live_watcher.character_modified.connect(self._on_live_character_modified)
        self.live_watcher.character_deleted.connect(lambda p: self.refresh_installed_data())
        self.live_watcher.start_watching(self.config_manager.get_game_path())

        # --- Controllers ---
        self.navigation = NavigationController(self)
        self.installation_controller = InstallationController(self.character_service, self.downloader, self.threadpool, self)
        self.backup_controller = BackupController(self.character_service, self)
        self.deployment_controller = DeploymentController(self.character_service, self.config_manager, self)
        self.loadout_controller = LoadoutController(self.character_service, self.collection_manager, self)
        
        # Connect Controller Signals
        self.installation_controller.install_started.connect(lambda msg: self.status_label.setText(msg))
        self.installation_controller.install_finished.connect(self._on_controller_install_finished)
        self.installation_controller.uninstall_finished.connect(self._on_controller_uninstall_finished)

        self.backup_controller.backup_started.connect(lambda msg: self.status_label.setText(msg))
        self.backup_controller.backup_finished.connect(self._on_backup_finished)
        self.backup_controller.characters_restored.connect(self._on_characters_restored)

        self.deployment_controller.deployment_started.connect(lambda msg: self.status_label.setText(msg))
        self.deployment_controller.deployment_finished.connect(self._on_deployment_finished)
        self.deployment_controller.game_launch_started.connect(lambda msg: self.show_toast("Launcher", msg))
        self.deployment_controller.game_launch_failed.connect(lambda err: QMessageBox.critical(self, "Launch Error", err))

        self.loadout_controller.loadout_deployment_started.connect(lambda name: self.status_label.setText(f"Deploying loadout: {name}..."))
        self.loadout_controller.loadout_deployed.connect(self._on_loadout_deployed)
        self.loadout_controller.loadout_deployment_failed.connect(self._on_loadout_deployment_failed)
        self.loadout_controller.bulk_add_finished.connect(self._on_bulk_add_finished)
        
        # Automation Service
        self.automation_service = AutomationService(self.config_manager, self.character_service)
        self.automation_service.log_message.connect(self.activity_panel.add_log_message)
        self.automation_service.start()

        # Setup Splash Overlay (Must be done last to overlay everything)
        self.setup_splash_overlay()
        
    def _on_live_character_created(self, meta):
        self.show_toast("Radar Live", f"Nuevo personaje detectado: {meta.filename}")
        self.sound_manager.play_success()
        self.refresh_installed_data()

    def _on_live_character_modified(self, meta):
        self.show_toast("Radar Live", f"Personaje modificado: {meta.filename}")
        self.refresh_installed_data()

    def handle_protocol_uri(self, uri: str):
        from src.services.uri_protocol import UriProtocolHandler
        success, msg = UriProtocolHandler.execute_uri(uri, self.config_manager)
        if success:
            self.show_toast(self.tr("success"), msg)
            self.refresh_installed_data()
        else:
            self.show_toast(self.tr("error"), msg)

    def on_files_changed_externally(self):
        """Called when changes occur in the game directory."""
        QTimer.singleShot(0, self.refresh_installed_data)

    def refresh_installed_data(self):
        # Refresh Installed Tab
        if hasattr(self, 'installed_tab'):
             self.installed_tab.load_characters()
        
        # Verify if current online/downloaded status changed (optional but heavier)
        # For now, let's just refresh the installed list which is the most critical.


    def logout(self):
        """Realiza un 'Soft Reset' animado regresando a la pantalla de Splash."""
        # 1. Crear Splash Screen (se crea visible por defecto en setup_splash_overlay)
        self.setup_splash_overlay()
        
        # 2. Iniciar animación de Fade In
        self.anim_logout = self.splash_overlay.fade_in()
        
        # 3. Conectar el reset logico al final de la animación
        self.anim_logout.finished.connect(self._perform_logout_reset)

    def _perform_logout_reset(self):
        """Lógica de limpieza ejecutada SOLO después de que el Splash cubre la pantalla."""
         # 1. Resetear UI (Hard Rebuild)
        self.rebuild_ui()
         
        # 2. Resetear Estado Interno
        self.stop_sync_flag = True
        self.is_loading = False

        # 3. Recargar Datos (Background)
        self.initial_load()

    def changeEvent(self, event):
        if event.type() == QEvent.WindowStateChange:
            # Force update of hover states when maximizing/restoring via titlebar
            QTimer.singleShot(0, self._force_hover_update)
            QTimer.singleShot(50, self._force_hover_update)
            
        super().changeEvent(event)

    def _force_hover_update(self):
        """
        Forces a refresh of the hover state for the widget under the mouse.
        This fixes the issue where hover animations freeze after maximizing via titlebar.
        """
        # 1. Process pending events (update_idletasks)
        QApplication.processEvents()
        
        # 2. Ensure window is active and has focus (critical for hover events)
        self.activateWindow()
        self.raise_()
        
        # 3. Get global mouse position
        global_pos = QCursor.pos()
        
        # 4. FIRST PASS: Generic Widget Wake-up
        widget = QApplication.widgetAt(global_pos)
        if widget:
            local_pos = widget.mapFromGlobal(global_pos)
            event = QMouseEvent(QEvent.MouseMove, local_pos, global_pos, Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            QApplication.sendEvent(widget, event)

        # 5. SPECIFIC PASS: Fix Character Cards (The main victim)
        # Iterate all cards to ensure their internal state matches reality
        cards = self.findChildren(CharacterCard)
        for card in cards:
            if not card.isVisible(): continue
            
            local_pos = card.mapFromGlobal(global_pos)
            is_inside = card.rect().contains(local_pos)
            
            # Reset/Force tracking
            if not card.hasMouseTracking():
                card.setMouseTracking(True)
                
            if is_inside:
                # Force "Enter/Move" logic
                card.setAttribute(Qt.WA_UnderMouse, True)
                
                # Send synthetic move to trigger 'mouseMoveEvent' which updates '_mouse_pos'
                evt = QMouseEvent(QEvent.MouseMove, local_pos, global_pos, Qt.NoButton, Qt.NoButton, Qt.NoModifier)
                QApplication.sendEvent(card, evt)
                
                # Force repaint
                card.update()
            else:
                # If card THINKS it's under mouse but isn't, force Leave
                if card.testAttribute(Qt.WA_UnderMouse):
                    card.setAttribute(Qt.WA_UnderMouse, False)
                    evt = QEvent(QEvent.Leave)
                    QApplication.sendEvent(card, evt)
                    card.update()

    def center_on_screen(self):
        primary_screen = QApplication.primaryScreen()
        if primary_screen:
            screen = primary_screen.availableGeometry()
            size = self.geometry()
            x = screen.x() + max(0, (screen.width() - size.width()) // 2)
            y = screen.y() + max(0, (screen.height() - size.height()) // 2)
            self.move(x, y)

    def rebuild_ui(self):
        """Destroys and recreates the UI components to apply new strings/state."""
        # Clean up known children
        if hasattr(self, 'drag_overlay'): self.drag_overlay.deleteLater()
        if hasattr(self, 'toast'): self.toast.deleteLater()
        
        # Replace Central Widget (kills everything inside)
        if self.centralWidget():
            self.centralWidget().deleteLater()
        
        # Reset Status Bar to prevent accumulation of widgets
        self.setStatusBar(None)
            
        # Re-apply language explicitely from config to ensure persistence
        lang = self.config_manager.config.get("language", "es")
        translator.set_language(lang)

        self.build_ui_content()
        self.apply_styles()
        # Ensure splash is on top
        if hasattr(self, 'splash_overlay'):
            self.splash_overlay.raise_()
            
    def setup_window_base(self):
        # Additional setup for main window specific
        self.setAcceptDrops(True)

    def build_ui_content(self):
        central_widget = QWidget()
        central_widget.setObjectName("CentralWidget")
        self.setCentralWidget(central_widget)
        
        # Blur Effect for Central Widget
        self.blur_effect = QGraphicsBlurEffect()
        self.blur_effect.setBlurRadius(15)
        self.blur_effect.setEnabled(False)
        central_widget.setGraphicsEffect(self.blur_effect)

        # Drag Overlay (Initially Hidden)
        self.drag_overlay = DragOverlay(self)
        self.drag_overlay.hide() 
        
        # Main Layout
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(0) # No spacing between title bar and content
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # --- Custom Title Bar ---
        self.title_bar = TitleBar(self.tr("window_title"), self)
        self.title_bar.minimize_clicked.connect(self.showMinimized)
        self.title_bar.maximize_clicked.connect(self.toggle_maximize)
        self.title_bar.close_clicked.connect(self.close)
        self.title_bar.mute_toggled.connect(self.sound_manager.set_muted)

        
        # Load initial mute state
        self.title_bar.set_mute_state(self.sound_manager.muted)
        
        main_layout.addWidget(self.title_bar)
        
        # --- Menu Bar ---
        self.custom_menu_bar = CustomMenuBar()
        main_layout.addWidget(self.custom_menu_bar)
        
        # Content Area (where the rest of the app lives)
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(20, 20, 20, 20)
        content_layout.setSpacing(20)
        main_layout.addWidget(content_widget)
        
        # --- Toolbar ---
        self.activity_panel = ActivityPanel(self)
        self.activity_panel.hide()
        # ActivityPanel is needed for logging signals even if not shown
        
        self.create_toolbar(content_layout)
        
        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True) # Cleaner look
        
        # 0. News Tab (Comms)
        from src.ui.tabs.news_tab import NewsTab
        self.news_tab = NewsTab(self.image_loader, self.threadpool, self)
        self.tabs.addTab(self.news_tab, "Comms Link")
        
        # 1. Online Tab
        self.online_tab = OnlineTab(self.config_manager, self.theme_manager, 
                                    self.scraper, self.image_loader, 
                                    self.sound_manager,
                                    self.threadpool, self)
        # Connect signals
        self.online_tab.character_clicked.connect(self.show_character_detail)
        self.online_tab.install_clicked.connect(self.install_character)
        self.online_tab.delete_clicked.connect(self.uninstall_character)
        self.online_tab.toast_requested.connect(self.show_toast)
        # status_label connection moved to footer setup
        
        self.tabs.addTab(self.online_tab, self.tr("tab_online"))
        
        self.create_tab = CreateTab(self.config_manager, self)
        self.tabs.addTab(self.create_tab, self.tr("tab_create"))
        
        self.installed_tab = InstalledTab(self.config_manager, self.character_service, self.image_loader, self.sound_manager, self)
        self.installed_tab.character_clicked.connect(self.show_character_detail)
        self.installed_tab.delete_clicked.connect(self.uninstall_character)
        self.installed_tab.bulk_delete_clicked.connect(self.uninstall_multiple_characters)
        self.installed_tab.bulk_delete_clicked.connect(self.uninstall_multiple_characters)
        self.tabs.addTab(self.installed_tab, self.tr("tab_installed"))

        # Get version dynamically
        try:
            from src.version import APP_VERSION
            current_ver = APP_VERSION
        except ImportError:
            current_ver = "2.3.0"

        self.about_tab = AboutTab(current_version=current_ver)
        self.tabs.addTab(self.about_tab, self.tr("tab_credits"))
        
        self.tabs.currentChanged.connect(self.on_tab_changed)

        content_layout.addWidget(self.tabs)
        
        # --- Footer ---
        self.footer = FooterBar(self)
        self.footer.set_status(self.tr("ready"))
        self.footer.set_version_text(f"V{current_ver}")
        self.footer.set_launch_text(self.tr("launch_game_btn"))
        self.footer.launch_clicked.connect(self.launch_game)
        
        # Map legacy status_label to footer's label so text updates work
        self.status_label = self.footer.status_label 
        
        # Re-connect signals that used status label if needed
        if hasattr(self, 'online_tab'):
             self.online_tab.status_updated.connect(self.status_label.setText)

        main_layout.addWidget(self.footer)

        # Config Menu
        self.setup_menu()
        
        # Toast
        self.toast = ToastNotification(self)

    def on_tab_changed(self, index):
        """Unified tab change handler."""
        # Notify Controller
        if hasattr(self, 'navigation'):
             pass

        # Logic for Discord Rich Presence
        if not hasattr(self, 'discord_manager') or not self.discord_manager:
            return

        if index == 0: # Comms Link
            self.discord_manager.update_presence("Comms Link", "Leyendo Noticias de RSI")
        elif index == 1: # Descargar (Online)
            self.discord_manager.update_presence("Descargar Personajes", "Explorando base de datos online")
        elif index == 2: # Crear (StarChar)
            self.discord_manager.update_presence("Editor StarChar", "Diseñando ADN de personaje")
        elif index == 3: # Instalados (Local)
            self.installed_tab.load_characters()
            count = len(self.installed_character_widgets)
            self.discord_manager.update_presence("Instalados (Local)", f"{count} Personajes Instalados")
        elif index == 4: # Créditos / Info
            self.discord_manager.update_presence("Créditos & Sistema", "BioMetrics Manager")

    def closeEvent(self, event):
        try:
            # Stop any running sync
            if hasattr(self, 'online_tab'):
                self.online_tab.stop_sync_flag = True
                self.online_tab.is_loading = False # Force flag reset
            
            # Clear any pending workers
            if hasattr(self, 'threadpool'):
                self.threadpool.clear()
            
            # Stop services
            if hasattr(self, 'live_watcher'):
                self.live_watcher.stop_watching()

            if hasattr(self, 'character_service'):
                self.character_service.stop_watcher()
                
            if hasattr(self, 'automation_service'):
                self.automation_service.stop()

            if hasattr(self, 'discord_manager'):
                self.discord_manager.close()
                
        except Exception as e:
            print(f"Error during shutdown: {e}")
            
        super().closeEvent(event)
        event.accept()
        
    def setup_ui(self):
        # Legacy stub for compatibility if needed, but redirects to split methods
        self.setup_window_base()
        self.build_ui_content()

    def initial_load(self):
        self.sound_manager.play_login()

        self.online_tab.load_characters()
        self.installed_tab.load_characters()
        if hasattr(self, 'tabs'):
            self.on_tab_changed(self.tabs.currentIndex())

    def show_toast(self, title, message):
        if hasattr(self, 'toast'):
             # Sound removed per user request (only roulette)
             # if "Error" in title: self.sound_manager.play_error()
             # elif "Success" in title or "Installed" in title: self.sound_manager.play_success()
             # else: self.sound_manager.play_hover() # Gentle ping
             
             self.toast.show_message(f"{title}: {message}")
        else:
            print(f"Toast: {title} - {message}")

    def on_load_error(self, error_msg):
        # self.sound_manager.play_error()
        self.is_loading = False
        if hasattr(self, 'sync_active'):
            self.sync_active = False
        self.status_label.setText(self.tr("error"))
        self.btn_reload.setEnabled(True)
        QMessageBox.warning(self, self.tr("error"), f"{error_msg}")
        
    def create_toolbar(self, parent_layout=None):
        # Manual Toolbar implementation
        # Manual Toolbar implementation
        self.toolbar_container = QWidget()
        # Style set in apply_styles
        self.toolbar_container.setStyleSheet("background-color: transparent;")
        toolbar_layout = QHBoxLayout(self.toolbar_container)
        toolbar_layout.setContentsMargins(10, 5, 10, 5)
        toolbar_layout.setSpacing(10)
        
        self.toolbar_btns = []
        
        # Helper to simplify buttons
        def add_tool_btn(text, callback, tooltip=""):
            btn = QPushButton(text)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(tooltip)
            btn.clicked.connect(callback)
            # Style handled in apply_styles
            toolbar_layout.addWidget(btn)
            self.toolbar_btns.append(btn)
            return btn
            
        add_tool_btn(self.tr("install_url"), self.open_url_install_dialog, self.tr("install_url_tooltip"))
        add_tool_btn(self.tr("install_file"), self.open_file_install_dialog, self.tr("install_file_tooltip"))
        
        # Separator line
        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setStyleSheet("color: #374151;")
        toolbar_layout.addWidget(sep)
        
        add_tool_btn(self.tr("roulette"), self.open_roulette, self.tr("roulette_tooltip"))
        
        # Separator line 2
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.VLine)
        sep2.setStyleSheet("color: #374151;")
        toolbar_layout.addWidget(sep2)
        
        toolbar_layout.addStretch()
        
        if parent_layout:
            parent_layout.addWidget(self.toolbar_container)


        
        # toolbar_layout.addStretch() # Already added above before launch button
        

            


    # --- Frameless Window Logic inherited from FramelessWindow ---

    def resizeEvent(self, event):
        # Trigger hover refresh on resize (especially effective for maximize/restore)
        QTimer.singleShot(0, self._force_hover_update)

        if hasattr(self, 'drag_overlay'):
             self.drag_overlay.resize(self.size())
             
        # Update detail modal geometry if it exists
        if hasattr(self, 'detail_modal') and self.detail_modal and self.detail_modal.isVisible():
             top_offset = self.title_bar.height() if hasattr(self, 'title_bar') else 0
             self.detail_modal.setGeometry(0, top_offset, self.width(), self.height() - top_offset)

        # Check if splash exists and is valid (not None)
        if getattr(self, 'splash_overlay', None) and self.splash_overlay.isVisible():
            # Cover the entire Window
            self.splash_overlay.resize(self.size())
            
        # Resize theme transition overlay if present
        if getattr(self, 'theme_overlay', None) and self.theme_overlay.isVisible():
            self.theme_overlay.resize(self.size())
             
        super().resizeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.center_on_screen()
        if getattr(self, 'splash_overlay', None) and self.splash_overlay.isVisible():
            self.splash_overlay.resize(self.size())

    # Duplicate on_tab_changed removed and merged into the main one above.

    def open_website(self):
        webbrowser.open("https://www.star-citizen-characters.com")

    def open_roulette(self):
        if not hasattr(self, "scraper") or not hasattr(self, "threadpool"):
            self.show_toast(self.tr("error"), "Online module not active.")
            return
        self.show_toast(self.tr("loading"), "Fetching random characters...")
        worker = RandomCharactersWorker(self.scraper, count=5)
        worker.signals.result.connect(self._on_random_characters_for_roulette)
        worker.signals.error.connect(self._on_roulette_random_error)
        self.threadpool.start(worker)

    def _on_random_characters_for_roulette(self, candidates):
        if not candidates:
            self.show_toast(self.tr("error"), "No random characters received. Try again.")
            return
        self._show_roulette(candidates)

    def _on_roulette_random_error(self, error_msg):
        self.show_toast(self.tr("error"), f"Could not load random characters: {error_msg}")

    def _show_roulette(self, candidates):
        self._roulette_dialog = RouletteDialog(candidates, self.image_loader, self.sound_manager, self)
        self._roulette_dialog.character_selected.connect(self.install_character)
        self._roulette_dialog.request_new_random.connect(self._on_roulette_request_new_random)
        self._roulette_dialog.exec()
        self._roulette_dialog = None

    def _on_roulette_request_new_random(self):
        if not getattr(self, "_roulette_dialog", None):
            return
        dlg = self._roulette_dialog
        dlg.btn_spin_again.setEnabled(False)
        dlg.btn_spin_again.setText(self.tr("loading"))
        worker = RandomCharactersWorker(self.scraper, count=5)
        worker.signals.result.connect(self._on_roulette_new_random_loaded)
        worker.signals.error.connect(self._on_roulette_spin_again_error)
        self.threadpool.start(worker)

    def _on_roulette_new_random_loaded(self, characters):
        dlg = getattr(self, "_roulette_dialog", None)
        if not dlg:
            return
        if characters:
            dlg.set_characters(characters)
            dlg.start_spin()
        dlg.btn_spin_again.setEnabled(True)
        dlg.btn_spin_again.setText(translator.get("roulette_spin"))

    def _on_roulette_spin_again_error(self, error_msg):
        self.show_toast(self.tr("error"), error_msg)
        dlg = getattr(self, "_roulette_dialog", None)
        if dlg and hasattr(dlg, "btn_spin_again"):
            dlg.btn_spin_again.setEnabled(True)
            dlg.btn_spin_again.setText(translator.get("roulette_spin"))

    def open_mission_roulette(self):
        from src.ui.components.mission_roulette import MissionRouletteDialog
        dlg = MissionRouletteDialog(self)
        dlg.exec()



    # --- Drag & Drop for Packs ---
    # --- Pack Logic moved to unified dropEvent ---

    def unpack_squadron_pack(self, path):
        self.show_toast("Importing", f"Unpacking {os.path.basename(path)}...")
        
        try:
            game_path = self.config_manager.get_game_path()
            if not os.path.exists(game_path):
                 QMessageBox.warning(self, "Error", "Game path not set.")
                 return
                 
            with zipfile.ZipFile(path, 'r') as zf:
                # Read Manifest if exists
                manifest = None
                if "manifest.json" in zf.namelist():
                    import json
                    data = zf.read("manifest.json")
                    manifest = json.loads(data)
                    
                # Extract all files (ignoring manifest in game dir? or just let it exist temporarily)
                # We filter to only .chf, .json, .jpg
                
                count = 0
                for name in zf.namelist():
                    if name.lower().endswith(('.chf', '.json', '.jpg')) and "manifest.json" not in name:
                        zf.extract(name, game_path)
                        count += 1
                        
                # If manifest has collection name, create it
                if manifest and "collection_name" in manifest:
                    col_name = manifest["collection_name"]
                    self.collection_manager.create_collection(col_name)
                    # Add characters to it
                    if "characters" in manifest:
                        for char_name in manifest["characters"]:
                            self.collection_manager.add_to_collection(col_name, char_name)
                    
                    self.show_toast("Success", f"Imported pack '{col_name}'")
                else:
                    self.show_toast("Success", f"Imported {count} files.")
            
            self.load_installed_characters()
            
        except Exception as e:
            QMessageBox.critical(self, "Import Error", str(e))



    def deploy_to_ptu(self):
        """Copies characters from current (LIVE) to PTU/EPTU/TECH-PREVIEW using DeploymentController."""
        self.deployment_controller.deploy_to_ptu()




    def load_installed_characters(self):
        if hasattr(self, 'installed_tab'):
            self.installed_tab.load_characters()

    def open_url_install_dialog(self):
        from PySide6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(self, self.tr("install_url"), self.tr("install_url") + ":")
        if ok and text:
            char = Character(name="Direct Download", url_detail="", image_url="", download_url=text)
            self.install_character(char)

    def open_file_install_dialog(self):
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(self, self.tr("install_file"), "", "Character Files (*.chf)")
        if file_path:
            self.install_from_file(file_path)

    def install_from_file(self, file_path):
        self.status_label.setText(self.tr("downloading"))
        try:
            if self.downloader.install_from_file(file_path):
                self.status_label.setText(self.tr("ready"))
                self.show_toast(self.tr("success"), self.tr("installed_msg"))
                self.load_installed_characters()
            else:
                self.status_label.setText(self.tr("error"))
                QMessageBox.warning(self, self.tr("error"), self.tr("error_install"))
        except Exception as e:
            self.on_install_error(str(e))

    def install_character(self, character):
        self.installation_controller.install_character(character)

    def _on_controller_install_finished(self, success, result):
        if success:
            # result is the character object
            self.on_install_success([result])
        else:
            # result is error message
            self.on_install_error(result)


    def on_install_success(self, result):
        # Result is list [character]
        char = result[0]
        self.status_label.setText(self.tr("ready"))
        self.show_toast(self.tr("installed"), self.tr("installed_msg"))
        
        # Update Detail Modal if open and matches
        if hasattr(self, 'detail_modal') and self.detail_modal and self.detail_modal.isVisible():
            if self.detail_modal.character.name == char.name:
                self.detail_modal.set_installed_state()
        
        # Update Online Tab
        if hasattr(self, 'online_tab'):
             self.online_tab.on_character_installed(char)
        
        # Refresh installed tab
        self.load_installed_characters()
                
    def on_install_error(self, error_msg):
        self.status_label.setText(self.tr("error"))
        QMessageBox.warning(self, self.tr("error"), error_msg)





            



    def open_install_folder(self):
        if hasattr(self, 'installed_tab'):
            self.installed_tab.open_install_folder()
            
    def uninstall_character(self, character):
        reply = QMessageBox.question(self, self.tr("confirm_uninstall"), 
                                   self.tr("confirm_uninstall_msg", name=character.name),
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                                   
        if reply == QMessageBox.Yes:
            self.installation_controller.uninstall_character(character)

    def _on_controller_uninstall_finished(self, success, message):
        if success:
             self.show_toast(self.tr("toast_uninstalled"), message)
             self.load_installed_characters()
             # We need to notify online tab too, but message doesn't carry the character object easily in this simplified signal.
             # Ideally we pass the ID back. For now, a full refresh or simple toast is okay.
             # To keep UI in sync, we can just trigger a general refresh or use the existing signals if we preserved the character ref.
             # Actually, let's just refresh installed tab which triggers 'model_updated' -> online tab sync.
        else:
            QMessageBox.warning(self, self.tr("error"), message)

    def _on_backup_finished(self, success: bool, message: str):
        if success:
            self.show_toast(self.tr("success"), message)
            self.status_label.setText(self.tr("ready"))
        else:
            QMessageBox.critical(self, self.tr("error"), message)
            self.status_label.setText(self.tr("error"))

    def _on_characters_restored(self, count: int):
        self.load_installed_characters()

    def _on_deployment_finished(self, success: bool, message: str, count: int, target_names: list):
        if not success and count == 0 and not target_names:
            QMessageBox.information(self, self.tr("title_deploy"), message)
        elif success:
            self.show_toast(self.tr("success"), self.tr("msg_deploy_success").format(count=count, envs=len(target_names)))
            QMessageBox.information(self, self.tr("title_deploy"), message)
        else:
            QMessageBox.critical(self, self.tr("error"), message)
        self.status_label.setText(self.tr("ready"))

    def _on_loadout_deployed(self, collection_name: str, deployed: int, stored: int):
        self.show_toast("Loadout Deployed", f"Active: {deployed}, Stored: {stored}")
        self.sound_manager.play_success()
        self.refresh_installed_data()
        self.status_label.setText(self.tr("ready"))

    def _on_loadout_deployment_failed(self, collection_name: str, error_msg: str):
        self.show_toast("Deployment Error", error_msg)
        self.sound_manager.play_error()
        self.status_label.setText(self.tr("error"))

    def _on_bulk_add_finished(self, collection_name: str, count: int):
        self.show_toast(self.tr("success"), f"Added {count} characters to {collection_name}")
        self.installed_tab.refresh_collections_ui()


    def uninstall_multiple_characters(self, characters):
        # Already confirmed in InstalledTab
        success_count = 0
        fail_count = 0
        
        try:
            for char in characters:
                if self.character_service.uninstall_character(char):
                    success_count += 1
                    # Update Online Tab for each
                    if hasattr(self, 'online_tab'):
                        self.online_tab.on_character_uninstalled(char)
                else:
                    fail_count += 1
            
            # Refresh list once
            self.installed_tab.load_characters()
            
            if success_count > 0:
                 self.show_toast(self.tr("success"), f"Uninstalled {success_count} characters.")
            
            if fail_count > 0:
                 QMessageBox.warning(self, self.tr("warning"), f"Failed to uninstall {fail_count} characters (files might be missing).")
                 
        except Exception as e:
            QMessageBox.critical(self, self.tr("error"), f"Error during bulk uninstall:\n{str(e)}")

    def show_installed_context_menu(self, character, pos):
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        
        # Collections
        col_menu = menu.addMenu("📂 Collections")
        
        # Add to new...
        act_new_col = col_menu.addAction("+ New Collection")
        act_new_col.triggered.connect(lambda: self.create_new_collection_for_char(character))
        
        col_menu.addSeparator()
        
        # Existing collections
        all_cols = self.collection_manager.get_all_collections()
        char_cols = self.collection_manager.get_character_collections(character.name)
        
        for col in all_cols:
            is_in = col in char_cols
            check_char = "✓ " if is_in else "  "
            act = col_menu.addAction(f"{check_char}{col}")
            act.triggered.connect(lambda checked=False, c=col, ch=character, i=is_in: 
                                  self.toggle_collection(c, ch, i))
            
        # Favorite & Tagging (Fleet Collections)
        sha = getattr(character, 'sha256', '')
        if sha and hasattr(self, 'installed_tab') and hasattr(self.installed_tab, 'fleet_manager'):
            is_fav = self.installed_tab.fleet_manager.is_favorite(sha)
            fav_text = "★ Quitar de Favoritos" if is_fav else "☆ Marcar como Favorito"
            act_fav = menu.addAction(fav_text)
            act_fav.triggered.connect(lambda: self.toggle_char_favorite(character, not is_fav, sha))

            act_tag = menu.addAction("🏷️ Gestionar Etiquetas...")
            act_tag.triggered.connect(lambda: self.open_tag_dialog_for_char(character, sha))

            act_inspect = menu.addAction("🧬 Inspeccionar .CHF")
            act_inspect.triggered.connect(lambda: self.inspect_char_chf(character))
            menu.addSeparator()

        # Edit Metadata
        act_edit = menu.addAction("✏️ Edit Metadata")
        act_edit.triggered.connect(lambda: self.open_edit_dialog(character))
        
        menu.addSeparator()
        
        # Uninstall
        act_uninstall = menu.addAction(self.tr("uninstall") if hasattr(self, 'tr') else "Uninstall")
        act_uninstall.triggered.connect(lambda: self.uninstall_character(character))
        
        menu.exec(pos)

    def toggle_char_favorite(self, character, is_fav, sha):
        if hasattr(self, 'installed_tab'):
            self.installed_tab.on_card_favorite_toggled(character, is_fav, sha)
            for w in self.installed_tab.character_widgets:
                if w.character == character:
                    w.set_favorite(is_fav)

    def open_tag_dialog_for_char(self, character, sha):
        from PySide6.QtWidgets import QInputDialog
        if hasattr(self, 'installed_tab') and hasattr(self.installed_tab, 'fleet_manager'):
            current_tags = ", ".join(self.installed_tab.fleet_manager.get_tags(sha))
            text, ok = QInputDialog.getText(
                self,
                "Etiquetas de Personaje",
                f"Etiquetas para '{character.name}' (separadas por comas):\nEj: UEE, Pirata, Médico, Industrial, Casual",
                text=current_tags,
            )
            if ok:
                tags = [t.strip() for t in text.split(",") if t.strip()]
                self.installed_tab.fleet_manager.set_tags(sha, tags, name=character.name)
                self.installed_tab.enhancements_panel.refresh_tags()
                self.show_toast(self.tr("success"), f"Etiquetas actualizadas para {character.name}")

    def inspect_char_chf(self, character):
        game_path = Path(self.config_manager.get_game_path())
        filename = character.local_filename or f"{character.name}.chf"
        chf_path = game_path / filename
        if chf_path.exists() and hasattr(self, 'installed_tab') and hasattr(self.installed_tab, 'enhancements_panel'):
            self.installed_tab.enhancements_panel.inspect_chf(str(chf_path))
        else:
            self.show_toast(self.tr("error"), "El archivo .chf no existe en el disco.")



    def open_edit_dialog(self, character):
        from src.ui.edit_dialog import EditCharacterDialog
        dlg = EditCharacterDialog(character, self)
        if dlg.exec():
            data = dlg.get_data()
            if self.character_service.update_character_metadata(
                character, data['name'], data['description'], data['tags'], data.get('author')
            ):
                self.show_toast(self.tr("success"), "Character updated")
                self.installed_tab.load_characters()

    def create_new_collection_for_char(self, character):
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "New Collection", "Collection Name:")
        if ok and name:
            if self.collection_manager.create_collection(name):
                self.collection_manager.add_to_collection(name, character.name)
                self.show_toast(self.tr("success"), f"Added to {name}")
                self.installed_tab.refresh_collections_ui() # We need to expose this
            else:
                QMessageBox.warning(self, "Error", "Collection already exists")

    def toggle_collection(self, col_name, character, is_in):
        if is_in:
            self.collection_manager.remove_from_collection(col_name, character.name)
            self.show_toast(self.tr("success"), f"Removed from {col_name}")
        else:
            self.collection_manager.add_to_collection(col_name, character.name)
            self.show_toast(self.tr("success"), f"Added to {col_name}")
            
        # Refresh UI? context menu will refresh on next open




    def on_tag_clicked(self, tag):
        """Called when a tag is clicked in the detail modal."""
        # Switch to Online Tab and search
        self.tabs.setCurrentWidget(self.online_tab)
        # Assuming tag is a string
        self.online_tab.set_search(tag)
        
        if hasattr(self, 'show_toast'):
            self.show_toast(self.tr("filter_placeholder"), f"Filtering by: {tag}")

    def show_character_detail(self, character):
        # Check if we already have a modal open for this character
        if hasattr(self, 'detail_modal') and self.detail_modal:
            # If it's the same character, just bring to front
            # Check safely
            try:
                if hasattr(self.detail_modal, 'character') and self.detail_modal.character.name == character.name:
                    self.detail_modal.show()
                    self.detail_modal.raise_()
                    self.detail_modal.activateWindow()
                    return
            except RuntimeError:
                # Object deleted
                self.detail_modal = None

            # If it's a different character, close the old one properly
            if self.detail_modal:
                 # Disconnect signals to avoid reference clearing issues
                 try:
                     self.detail_modal.closed.disconnect()
                 except (RuntimeError, TypeError):
                     pass
                     
                 if self.detail_modal.isVisible():
                     self.detail_modal.close()
                 self.detail_modal.deleteLater()
             
        # Instantiate as child widget
        self.detail_modal = CharacterDetailModal(character, self.image_loader, self)
        
        # Connect actions
        self.detail_modal.install_clicked.connect(self.install_character)
        self.detail_modal.tag_clicked.connect(self.on_tag_clicked) 
        self.detail_modal.fav_clicked.connect(self.on_modal_fav_clicked)
        # Clear reference on close
        self.detail_modal.closed.connect(lambda: setattr(self, 'detail_modal', None))
        
        # Initial Positioning
        top_offset = self.title_bar.height() if hasattr(self, 'title_bar') else 0
        self.detail_modal.setGeometry(0, top_offset, self.width(), self.height() - top_offset)
        
        self.detail_modal.show()
        self.detail_modal.raise_()



    def export_backup(self):
        self.backup_controller.export_backup(self)

    def import_backup(self):
        self.backup_controller.import_backup(self)


    def setup_menu(self):
        menubar = self.custom_menu_bar
        menubar.clear()
        
        # File Menu
        file_menu = menubar.addMenu(self.tr("menu_file"))
        
        config_action = file_menu.addAction(self.tr("menu_config"))
        config_action.triggered.connect(self.open_config_dialog)
        
        backup_action = file_menu.addAction(self.tr("menu_backup"))
        backup_action.triggered.connect(self.export_backup)

        import_backup_action = file_menu.addAction(self.tr("menu_import_backup"))
        import_backup_action.triggered.connect(self.import_backup)
        
        file_menu.addSeparator()
        
        logout_action = file_menu.addAction(self.tr("menu_logout") if translator.get("menu_logout") else "Cerrar Sesión")
        logout_action.triggered.connect(self.logout)
        
        exit_action = file_menu.addAction(self.tr("menu_exit"))
        exit_action.triggered.connect(self.close)
        
        # Tools Menu
        tools_menu = menubar.addMenu(self.tr("menu_tools"))
        
        open_folder_action = tools_menu.addAction(self.tr("open_install_folder"))
        open_folder_action.triggered.connect(self.open_install_folder)

        deploy_ptu_action = tools_menu.addAction(self.tr("deploy_ptu") if hasattr(self, 'tr') else "Deploy to PTU/EPTU")
        deploy_ptu_action.triggered.connect(self.deploy_to_ptu)
        
        tools_menu.addSeparator()



        
        # Language Menu
        lang_menu = menubar.addMenu(self.tr("menu_language"))
        
        from PySide6.QtGui import QActionGroup, QAction
        lang_group = QActionGroup(self)
        
        current_lang = self.config_manager.config.get("language", "es")
        
        for code, name in LANGUAGES.items():
            action = QAction(name, self, checkable=True)
            if code == current_lang:
                action.setChecked(True)
            action.setData(code)
            action.triggered.connect(lambda checked, c=code: self.change_language(c))
            lang_group.addAction(action)
            lang_menu.addAction(action)



        # Help Menu
        help_menu = menubar.addMenu(self.tr("menu_help"))
        
        self.action_show_logs = help_menu.addAction(self.tr("show_logs"))
        self.action_show_logs.triggered.connect(self.show_logs)
        
        self.action_check_update = help_menu.addAction(self.tr("menu_check_update"))
        self.action_check_update.triggered.connect(lambda: self.check_for_updates(manual=True))

    def change_language(self, lang_code):
        if lang_code != self.config_manager.config.get("language"):
            self.config_manager.config["language"] = lang_code
            self.config_manager.save_config()
            translator.set_language(lang_code)
            self.show_toast(self.tr("menu_language"), self.tr("restart_lang"))
            
    def tr(self, key, **kwargs):
        return translator.get(key, **kwargs)

    def check_for_updates(self, manual=False):
        if manual:
            self.manual_check_pending = True
            self.status_label.setText(self.tr("update_checking"))
            if hasattr(self, 'action_check_update'):
                self.action_check_update.setEnabled(False)

        if self.is_checking_updates:
            return
            
        self.is_checking_updates = True
        self.update_watchdog.start(20000)

        worker = UpdateWorker(UpdateManager)
        worker.signals.result.connect(self._on_update_result)
        worker.signals.error.connect(self._on_update_error)
        self.threadpool.start(worker)

    def _on_update_cleanup(self):
        self.update_watchdog.stop()
        self.is_checking_updates = False
        was_manual = self.manual_check_pending
        self.manual_check_pending = False
        
        if hasattr(self, 'action_check_update'):
            self.action_check_update.setEnabled(True)
        self.status_label.setText(self.tr("ready"))
        return was_manual

    def _on_update_result(self, result):
        exists, manifest = result
        is_manual = self._on_update_cleanup()
        
        if exists:
            dialog = UpdateDialog(manifest, self)
            dialog.exec()
        elif is_manual:
            QMessageBox.information(self, self.tr("updater_title"), self.tr("update_manual_latest"))

    def _on_update_error(self, err):
        is_manual = self._on_update_cleanup()
        if is_manual:
            QMessageBox.warning(self, self.tr("error"), self.tr("update_check_error", error=err))

    def _on_update_timeout(self):
        print("Update check timed out. Resetting state.")
        self._on_update_cleanup()

    def apply_styles(self, theme_mode=None):
        if theme_mode is None:
            theme_mode = self.theme_manager.get_effective_theme()
            
        # Check if we should animate (only if window is visible and populated)
        should_animate = self.isVisible() and hasattr(self, 'online_tab')
        
        if should_animate:
            # 1. Grab current state
            pixmap = self.grab()
            
            # 2. Create Overlay
            self.theme_overlay = QLabel(self)
            self.theme_overlay.setPixmap(pixmap)
            self.theme_overlay.setGeometry(0, 0, self.width(), self.height())
            self.theme_overlay.show()
            
            # 3. Apply Opacity Effect
            self.theme_opacity_effect = QGraphicsOpacityEffect(self.theme_overlay)
            self.theme_overlay.setGraphicsEffect(self.theme_opacity_effect)
            
            # 4. Create Animation
            self.theme_anim = QPropertyAnimation(self.theme_opacity_effect, b"opacity")
            self.theme_anim.setDuration(400) # 400ms transition
            self.theme_anim.setStartValue(1.0)
            self.theme_anim.setEndValue(0.0)
            self.theme_anim.setEasingCurve(QEasingCurve.InOutQuad)
            self.theme_anim.finished.connect(self._cleanup_theme_transition)
            
        # ThemeColors is the single source of truth: only 'light' is a light theme.
        is_dark = ThemeColors(theme_mode).is_dark
        self.setStyleSheet(get_stylesheet(theme_mode))
        
        # Update Tabs
        if hasattr(self, 'online_tab'):
            self.online_tab.update_theme(is_dark)
        if hasattr(self, 'installed_tab'):
            self.installed_tab.update_theme(is_dark)
        if hasattr(self, 'create_tab'):
            self.create_tab.update_theme(is_dark)
        if hasattr(self, 'about_tab'):
            self.about_tab.update_theme(is_dark)
            
        if hasattr(self, 'toast'):
            self.toast.update_theme(is_dark)
        if hasattr(self, 'drag_overlay'):
             self.drag_overlay.update_theme(is_dark)

        # Update Hero/Toolbar if present (Managed by OnlineTab/InstalledTab mostly now)
        # But MainWindow has custom menu bar, title bar, etc.
        # Title bar updates itself? No, we might need to update it.
        if hasattr(self, 'title_bar'):
             # TitleBar might need update_theme method if not using stylesheet inheritance
             pass
             
        if should_animate:
            self.theme_anim.start()

    def _cleanup_theme_transition(self):
        if hasattr(self, 'theme_overlay'):
            self.theme_overlay.deleteLater()
            del self.theme_overlay
             
    def open_config_dialog(self):
        dialog = SettingsDialog(self.config_manager, self.theme_manager, self)
        if dialog.exec():
            self.status_label.setText(self.tr("settings_saved"))
            # Reload settings
            if hasattr(self, 'online_tab') and not self.online_tab.all_characters:
                self.online_tab.load_characters()
            self.installed_tab.load_characters()

    def setup_splash_overlay(self):
        """Creates the splash screen overlay covering the main window."""
        self.statusBar().hide() # Hide status bar during splash
        
        # Instantiate the new separated component
        self.splash_overlay = SplashOverlayWidget(self)
        # Ensure it covers the whole window
        self.splash_overlay.setGeometry(self.rect())
        self.splash_overlay.show()
        
        # Connect signals
        self.splash_overlay.finished.connect(self.on_splash_finished)

    def on_splash_finished(self):
        self.statusBar().show()
        # Splash cleans itself up
        self.splash_overlay = None

    # --- Drag & Drop ---
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            # Check for valid extensions
            urls = event.mimeData().urls()
            if any(u.toLocalFile().lower().endswith(('.chf', '.zip', '.scpack')) for u in urls):
                event.acceptProposedAction()
                self.drag_overlay.show()
                self.drag_overlay.raise_()
                return
        event.ignore()

    def dragLeaveEvent(self, event):
        self.drag_overlay.hide()
        event.accept()

    def dropEvent(self, event):
        self.drag_overlay.hide()
        urls = event.mimeData().urls()
        
        valid_files = [u.toLocalFile() for u in urls if u.toLocalFile().lower().endswith(('.chf', '.zip', '.scpack'))]
        
        if valid_files:
            event.acceptProposedAction()
            # Handle first file for now, or loop
            for fpath in valid_files:
                if fpath.lower().endswith('.scpack'):
                     self.unpack_squadron_pack(fpath)
                     
                elif fpath.lower().endswith('.zip'):
                    # Assume it's a backup? or a character zip?
                    # If it's a backup restore:
                    if "backup" in fpath.lower():
                        reply = QMessageBox.question(self, "Restore Backup", "Is this a backup file you want to restore?", 
                                                   QMessageBox.Yes | QMessageBox.No)
                        if reply == QMessageBox.Yes:
                             count = self.character_service.restore_backup(fpath)
                             self.show_toast(self.tr("success"), f"Restored {count} characters")
                             self.load_installed_characters()
                             continue
                    
                    # Otherwise, maybe handle generic zip import if supported? 
                    # Currently we only support .chf files explicitly or backups.
                    self.show_toast("Info", "ZIP import handling is limited to backups for now.")
                    
                elif fpath.lower().endswith('.chf'):
                    self.install_from_file(fpath)
        else:
            event.ignore()

    def on_modal_fav_clicked(self, character, is_fav):
        if is_fav:
            self.config_manager.add_favorite(character.name)
        else:
            self.config_manager.remove_favorite(character.name)
        
        self.config_manager.save_config()
        
        # If OnlineTab is loaded, update its view too
        if hasattr(self, 'online_tab'):
            # This is a bit inefficient but safe - refresh local state of cards
            for widget in self.online_tab.character_widgets:
                if hasattr(widget, 'character') and widget.character.name == character.name:
                    widget.set_favorite(is_fav)

    def show_logs(self):
        from src.ui.widgets import LogViewerDialog
        dlg = LogViewerDialog(self)
        dlg.exec()



    def on_bulk_add_collection(self, characters, collection_name):
        self.loadout_controller.bulk_add_to_collection(characters, collection_name)

    def on_deploy_loadout(self, collection_name):
        self.loadout_controller.deploy_loadout(collection_name)

    def launch_game(self):
        """Attempts to launch the RSI Launcher or Star Citizen via DeploymentController."""
        self.deployment_controller.launch_game()




