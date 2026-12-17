import os
import shutil
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from PySide6.QtCore import QObject, Signal, QFileSystemWatcher, QTimer
from src.core.chf_inspector import ChfInspector, ChfMetadata

logger = logging.getLogger(__name__)


class LiveCharacterWatcher(QObject):
    """
    Real-time radar and file watcher for Star Citizen CustomCharacters directories.
    Uses QFileSystemWatcher with a 450 ms debounce timer to avoid reading incomplete files
    while the game writes them. Emits Qt signals and performs optional auto-backups on in-game creation.
    """
    character_created = Signal(object)   # ChfMetadata
    character_modified = Signal(object)  # ChfMetadata
    character_deleted = Signal(str)      # str (absolute path)
    radar_status_changed = Signal(bool, str)  # is_active, status_message

    def __init__(
        self,
        parent: Optional[QObject] = None,
        debounce_ms: int = 450,
        auto_backup: bool = True,
        backup_dir: Optional[Union[str, Path]] = None,
    ):
        super().__init__(parent)
        self.debounce_ms = debounce_ms
        self.auto_backup = auto_backup
        self.backup_dir = Path(backup_dir) if backup_dir else None

        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(self._schedule_scan)
        self._watcher.fileChanged.connect(self._schedule_scan)

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(self.debounce_ms)
        self._debounce_timer.timeout.connect(self._scan_and_process_changes)

        self._watched_dirs: List[Path] = []
        # State: str(file_path) -> (mtime, size, sha256)
        self._known_state: Dict[str, Tuple[float, int, str]] = {}
        self._is_active = False

    @property
    def is_active(self) -> bool:
        return self._is_active

    def set_auto_backup(self, enabled: bool, backup_dir: Optional[Union[str, Path]] = None):
        self.auto_backup = enabled
        if backup_dir:
            self.backup_dir = Path(backup_dir)

    def start_watching(self, path: Union[str, Path]) -> bool:
        """Starts monitoring the specified directory."""
        dir_path = Path(path).resolve()

        if not dir_path.exists():
            try:
                dir_path.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                logger.error(f"Cannot watch non-existent path: {dir_path}: {e}")
                self._is_active = False
                self.radar_status_changed.emit(False, f"Offline: Path not found ({dir_path.name})")
                return False

        if dir_path in self._watched_dirs:
            return True

        self._watched_dirs.append(dir_path)
        self._watcher.addPath(str(dir_path))

        # Initial baseline snapshot of existing files (without emitting 'created' events)
        self._take_snapshot(dir_path)

        self._is_active = True
        logger.info(f"LiveCharacterWatcher started on {dir_path} (debounce {self.debounce_ms}ms)")
        self.radar_status_changed.emit(True, f"Radar Active: Monitoring {dir_path.name}")
        return True

    def stop_watching(self):
        """Stops monitoring all directories."""
        self._debounce_timer.stop()
        if self._watched_dirs:
            paths = [str(d) for d in self._watched_dirs]
            self._watcher.removePaths(paths)
            self._watched_dirs.clear()

        self._known_state.clear()
        self._is_active = False
        logger.info("LiveCharacterWatcher stopped.")
        self.radar_status_changed.emit(False, "Radar Inactive")

    def _schedule_scan(self, path: str = ""):
        """Triggered on directory or file change; resets debounce timer."""
        self._debounce_timer.start(self.debounce_ms)

    def _take_snapshot(self, directory: Path):
        """Records initial state of existing .chf files without emitting signals."""
        try:
            for chf_file in directory.glob("*.chf"):
                if chf_file.is_file():
                    meta = ChfInspector.inspect(chf_file)
                    if meta.is_valid:
                        self._known_state[str(chf_file.resolve())] = (
                            meta.modified_time,
                            meta.file_size,
                            meta.sha256,
                        )
        except Exception as e:
            logger.error(f"Error taking baseline snapshot in {directory}: {e}")

    def _perform_auto_backup(self, meta: ChfMetadata):
        """Creates an automatic backup with timestamp and short hash for a new character."""
        try:
            # Determine target backup directory
            target_dir = self.backup_dir
            if not target_dir:
                # Default to parent folder's '_backups/live_radar'
                target_dir = meta.path.parent / "_backups" / "live_radar"

            target_dir.mkdir(parents=True, exist_ok=True)

            short_hash = meta.sha256[:8] if meta.sha256 else "valid"
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"{meta.path.stem}_{timestamp}_{short_hash}.chf"
            backup_path = target_dir / backup_filename

            shutil.copy2(meta.path, backup_path)
            logger.info(f"Live radar auto-backup created: {backup_path}")
        except Exception as e:
            logger.error(f"Failed to create auto-backup for {meta.path}: {e}")

    def _scan_and_process_changes(self):
        """Executes debounced scan over watched directories and emits Qt signals."""
        for directory in list(self._watched_dirs):
            if not directory.exists():
                continue

            current_files_on_disk: Dict[str, Path] = {}
            try:
                for chf in directory.glob("*.chf"):
                    if chf.is_file():
                        current_files_on_disk[str(chf.resolve())] = chf
            except Exception as e:
                logger.error(f"Error reading directory {directory}: {e}")
                continue

            # 1. Detect deleted files (in known state for this dir, but not on disk)
            known_in_this_dir = [
                path_str for path_str in self._known_state.keys()
                if Path(path_str).parent == directory
            ]
            for path_str in known_in_this_dir:
                if path_str not in current_files_on_disk:
                    del self._known_state[path_str]
                    logger.info(f"Character deleted detected: {path_str}")
                    self.character_deleted.emit(path_str)

            # 2. Detect created or modified files
            for path_str, file_path in current_files_on_disk.items():
                meta = ChfInspector.inspect(file_path)
                if not meta.is_valid:
                    # File might still be in the middle of being written, skip until stable
                    continue

                if path_str not in self._known_state:
                    # New character created in-game!
                    self._known_state[path_str] = (meta.modified_time, meta.file_size, meta.sha256)
                    logger.info(f"Character created detected: {meta.filename} (SHA: {meta.sha256[:8]})")

                    if self.auto_backup:
                        self._perform_auto_backup(meta)

                    self.character_created.emit(meta)
                else:
                    # Existing character: check if modified
                    old_mtime, old_size, old_sha = self._known_state[path_str]
                    if meta.sha256 != old_sha or meta.file_size != old_size:
                        self._known_state[path_str] = (meta.modified_time, meta.file_size, meta.sha256)
                        logger.info(f"Character modified detected: {meta.filename}")
                        self.character_modified.emit(meta)
