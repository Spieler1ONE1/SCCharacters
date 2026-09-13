import json
from datetime import datetime, timedelta

from src.core.backup_manager import BackupManager


class Config:
    def __init__(self, config_dir):
        self.config_dir = str(config_dir)


def test_create_snapshot_writes_history(tmp_path):
    character = tmp_path / "Alice.chf"
    character.write_text("original")
    manager = BackupManager(Config(tmp_path / "config"))

    snapshot = manager.create_snapshot(str(character), reason="test")

    assert snapshot is not None
    history_path = tmp_path / "config" / "Backups" / "Alice" / "history.json"
    history = json.loads(history_path.read_text())
    assert len(history) == 1
    assert history[0]["reason"] == "test"
    assert (history_path.parent / history[0]["filename"]).read_text() == "original"


def test_rotates_backups_to_ten_snapshots(tmp_path, monkeypatch):
    character = tmp_path / "Alice.chf"
    manager = BackupManager(Config(tmp_path / "config"))
    current = datetime(2026, 1, 1)

    class Clock:
        @classmethod
        def now(cls):
            nonlocal current
            value = current
            current += timedelta(seconds=1)
            return value

    monkeypatch.setattr("src.core.backup_manager.datetime", Clock)
    for index in range(11):
        character.write_text(str(index))
        assert manager.create_snapshot(str(character)) is not None

    history = manager.list_snapshots("Alice")
    assert len(history) == 10
    assert not (tmp_path / "config" / "Backups" / "Alice" / "20260101_000000_Alice.chf").exists()


def test_restores_snapshot(tmp_path):
    source_dir = tmp_path / "game"
    source_dir.mkdir()
    character = source_dir / "Alice.chf"
    character.write_text("before")
    manager = BackupManager(Config(tmp_path / "config"))
    manager.create_snapshot(str(character))
    entry = manager.list_snapshots("Alice")[0]

    character.write_text("after")
    restored_dir = tmp_path / "restored"
    assert manager.restore_snapshot(entry, str(restored_dir)) is True
    assert (restored_dir / "Alice.chf").read_text() == "before"
