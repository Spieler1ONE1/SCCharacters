import os
import shutil
import json
from datetime import datetime
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

class BackupManager:
    """
    Manages automatic backups (snapshots) of characters before replacement.
    Implements a 'Time Capsule' feature.
    """
    def __init__(self, config_manager):
        self.config_manager = config_manager
        # Store backups in %AppData%/SCCharacters/Backups or local
        self.backup_dir = os.path.join(self.config_manager.config_dir, "Backups")
        self._ensure_dir()

    def _ensure_dir(self):
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir)

    def create_snapshot(self, char_path: str, reason: str = "Pre-Install"):
        """
        Creates a timestamped snapshot of a character file before it is overwritten.
        char_path: Full path to the .chf file being replaced.
        """
        if not os.path.exists(char_path):
            return None # Nothing to backup

        try:
            filename = os.path.basename(char_path)
            char_name = os.path.splitext(filename)[0]
            
            # Timestamp format: YYYYMMDD_HHMMSS
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Create folder for this character's history
            char_backup_dir = os.path.join(self.backup_dir, char_name)
            if not os.path.exists(char_backup_dir):
                os.makedirs(char_backup_dir)
                
            # Copy .chf
            dest_chf = os.path.join(char_backup_dir, f"{timestamp}_{filename}")
            shutil.copy2(char_path, dest_chf)
            
            # Backup metadata/thumb if exists
            json_src = char_path.replace(".chf", ".json")
            if os.path.exists(json_src):
                 shutil.copy2(json_src, os.path.join(char_backup_dir, f"{timestamp}_{char_name}.json"))
                 
            # Log Metadata
            manifest_path = os.path.join(char_backup_dir, "history.json")
            history = []
            if os.path.exists(manifest_path):
                try:
                    with open(manifest_path, 'r') as f:
                        history = json.load(f)
                except (OSError, ValueError) as e:
                    logger.warning(f"Could not read backup history {manifest_path}: {e}")
                
            entry = {
                "timestamp": timestamp,
                "reason": reason,
                "filename": f"{timestamp}_{filename}",
                "original_path": char_path
            }
            history.insert(0, entry) # Newest first
            
            # Limit history per char (e.g. max 10)
            if len(history) > 10:
                # Remove old files
                to_remove = history[10:]
                history = history[:10]
                for old in to_remove:
                    filename = old.get("filename") if isinstance(old, dict) else None
                    if not filename:
                        continue
                    old_file = os.path.join(char_backup_dir, filename)
                    try:
                        if os.path.exists(old_file):
                            os.remove(old_file)
                        # Remove companion json check omitted for brevity or implement if critical
                    except OSError as e:
                        logger.warning(f"Could not remove old backup {old_file}: {e}")
            
            with open(manifest_path, 'w') as f:
                json.dump(history, f, indent=4)
                
            logger.info(f"Snapshot created for {char_name}: {timestamp}")
            return dest_chf
            
        except Exception as e:
            logger.error(f"Failed to create snapshot: {e}")
            return None

    def list_snapshots(self, char_name: str):
        """Returns list of backups for a given character name."""
        # Sanitize char_name just in case
        safe_name = char_name 
        # Actually we need to match how create_snapshot derived the folder name from the file
        # This assumes char_name matches the file name standard.
        
        path = os.path.join(self.backup_dir, safe_name, "history.json")
        if os.path.exists(path):
            with open(path, 'r') as f:
                return json.load(f)
        return []

    def restore_snapshot(self, snapshot_entry: dict, target_dir: str) -> bool:
        """
        Restores a snapshot to the game directory, including companion .json metadata if present.
        """
        try:
            filename = snapshot_entry.get("filename")
            if not filename:
                return False

            original_path = snapshot_entry.get("original_path", "")
            if original_path:
                original_name = os.path.basename(original_path)
            else:
                original_name = filename[16:] if len(filename) > 16 else filename

            char_name = os.path.splitext(original_name)[0]
            char_backup_dir = os.path.join(self.backup_dir, char_name)
            src_chf = os.path.join(char_backup_dir, filename)

            if not os.path.isfile(src_chf):
                return False

            os.makedirs(target_dir, exist_ok=True)
            shutil.copy2(src_chf, os.path.join(target_dir, original_name))

            # Also restore companion json if it was snapshotted
            timestamp = snapshot_entry.get("timestamp")
            if not timestamp and len(filename) >= 15:
                timestamp = filename[:15]

            if timestamp:
                json_backup = os.path.join(char_backup_dir, f"{timestamp}_{char_name}.json")
                if os.path.isfile(json_backup):
                    shutil.copy2(json_backup, os.path.join(target_dir, f"{char_name}.json"))

            logger.info(f"Restored snapshot {filename} to {target_dir}/{original_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to restore snapshot: {e}")
            return False

    def restore_latest(self, char_name: str, target_dir: str) -> bool:
        """Restores the most recent backup using manifest metadata."""
        snaps = self.list_snapshots(char_name)
        if not snaps:
            return False
        return self.restore_snapshot(snaps[0], target_dir)

