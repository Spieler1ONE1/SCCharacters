import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path
from src.ui.controllers.deployment_controller import DeploymentController
from src.core.character_service import CharacterService
from src.core.config_manager import ConfigManager

def test_deployment_controller_deploy_success(qapp):
    mock_service = MagicMock(spec=CharacterService)
    mock_config = MagicMock(spec=ConfigManager)
    mock_service.deploy_to_ptu.return_value = (3, 2, ["PTU", "EPTU"])

    controller = DeploymentController(mock_service, mock_config)

    started_events = []
    finished_events = []
    controller.deployment_started.connect(started_events.append)
    controller.deployment_finished.connect(lambda ok, msg, cnt, tgts: finished_events.append((ok, msg, cnt, tgts)))

    controller.deploy_to_ptu()

    assert mock_service.deploy_to_ptu.called
    assert len(started_events) == 1
    assert len(finished_events) == 1
    ok, msg, cnt, tgts = finished_events[0]
    assert ok is True
    assert cnt == 3
    assert tgts == ["PTU", "EPTU"]

def test_deployment_controller_deploy_no_envs(qapp):
    mock_service = MagicMock(spec=CharacterService)
    mock_config = MagicMock(spec=ConfigManager)
    mock_service.deploy_to_ptu.return_value = (0, 0, [])

    controller = DeploymentController(mock_service, mock_config)

    finished_events = []
    controller.deployment_finished.connect(lambda ok, msg, cnt, tgts: finished_events.append((ok, msg, cnt, tgts)))

    controller.deploy_to_ptu()

    assert len(finished_events) == 1
    ok, msg, cnt, tgts = finished_events[0]
    assert ok is False
    assert cnt == 0
    assert tgts == []

def test_deployment_controller_launch_game_missing_path(qapp):
    mock_service = MagicMock(spec=CharacterService)
    mock_config = MagicMock(spec=ConfigManager)
    mock_config.get_game_path.return_value = ""

    controller = DeploymentController(mock_service, mock_config)

    failed_events = []
    controller.game_launch_failed.connect(failed_events.append)

    controller.launch_game()

    assert len(failed_events) == 1
    assert "not configured" in failed_events[0]
