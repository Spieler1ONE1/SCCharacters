import os
import logging
from datetime import datetime
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QFileDialog

logger = logging.getLogger(__name__)

class BackupController(QObject):
    """
    Controller responsible for handling character backups (exporting and importing).
    Decouples backup business logic and UI dialogs from MainWindow.
    """
    backup_started = Signal(str)           # message
    backup_finished = Signal(bool, str)    # success, message
    characters_restored = Signal(int)      # count of restored characters

    def __init__(self, character_service, parent=None):
        super().__init__(parent)
        self._character_service = character_service

    def export_backup(self, parent_widget=None):
        """Opens a file dialog to choose a backup destination and exports characters."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_filename = f"StarCitizen_Characters_Backup_{timestamp}.zip"

            parent = parent_widget or (self.parent() if isinstance(self.parent(), object) else None)
            path, _ = QFileDialog.getSaveFileName(
                parent,
                "Export Backup",
                default_filename,
                "Zip Files (*.zip)"
            )

            if not path:
                return

            self.backup_started.emit("Creating backup...")
            self._character_service.create_backup(path)

            filename = os.path.basename(path)
            self.backup_finished.emit(True, f"Backup created successfully: {filename}")
            logger.info(f"Backup created: {path}")

        except Exception as e:
            logger.error(f"Backup export failed: {e}")
            self.backup_finished.emit(False, f"Backup error: {str(e)}")

    def import_backup(self, parent_widget=None):
        """Opens a file dialog to select a backup zip and restores it."""
        try:
            parent = parent_widget or (self.parent() if isinstance(self.parent(), object) else None)
            path, _ = QFileDialog.getOpenFileName(
                parent,
                "Import Backup",
                "",
                "Zip Files (*.zip)"
            )

            if not path:
                return

            self.backup_started.emit("Restoring backup...")
            count = self._character_service.restore_backup(path)

            self.backup_finished.emit(True, f"Successfully restored {count} characters.")
            self.characters_restored.emit(count)
            logger.info(f"Restored {count} characters from: {path}")

        except Exception as e:
            logger.error(f"Backup restore failed: {e}")
            self.backup_finished.emit(False, f"Import error: {str(e)}")
