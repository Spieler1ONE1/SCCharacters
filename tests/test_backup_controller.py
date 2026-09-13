import pytest
from unittest.mock import MagicMock, patch
from src.ui.controllers.backup_controller import BackupController
from src.core.character_service import CharacterService

def test_backup_controller_export_success(qapp):
    mock_service = MagicMock(spec=CharacterService)
    controller = BackupController(mock_service)

    started_msgs = []
    finished_events = []

    controller.backup_started.connect(started_msgs.append)
    controller.backup_finished.connect(lambda ok, msg: finished_events.append((ok, msg)))

    with patch("PySide6.QtWidgets.QFileDialog.getSaveFileName", return_value=("/path/to/backup.zip", "Zip Files (*.zip)")):
        controller.export_backup()

    assert mock_service.create_backup.called
    assert len(started_msgs) == 1
    assert len(finished_events) == 1
    assert finished_events[0][0] is True
    assert "backup.zip" in finished_events[0][1]

def test_backup_controller_export_cancelled(qapp):
    mock_service = MagicMock(spec=CharacterService)
    controller = BackupController(mock_service)

    finished_events = []
    controller.backup_finished.connect(lambda ok, msg: finished_events.append((ok, msg)))

    with patch("PySide6.QtWidgets.QFileDialog.getSaveFileName", return_value=("", "")):
        controller.export_backup()

    assert not mock_service.create_backup.called
    assert len(finished_events) == 0

def test_backup_controller_import_success(qapp):
    mock_service = MagicMock(spec=CharacterService)
    mock_service.restore_backup.return_value = 5
    controller = BackupController(mock_service)

    finished_events = []
    restored_counts = []

    controller.backup_finished.connect(lambda ok, msg: finished_events.append((ok, msg)))
    controller.characters_restored.connect(restored_counts.append)

    with patch("PySide6.QtWidgets.QFileDialog.getOpenFileName", return_value=("/path/to/backup.zip", "Zip Files (*.zip)")):
        controller.import_backup()

    assert mock_service.restore_backup.called
    assert len(finished_events) == 1
    assert finished_events[0][0] is True
    assert restored_counts == [5]
