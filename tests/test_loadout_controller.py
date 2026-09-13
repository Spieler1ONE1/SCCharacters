import pytest
from unittest.mock import MagicMock
from src.ui.controllers.loadout_controller import LoadoutController
from src.core.character_service import CharacterService
from src.core.collection_manager import CollectionManager
from src.core.models import Character

def test_loadout_controller_deploy(qapp):
    mock_service = MagicMock(spec=CharacterService)
    mock_collection_mgr = MagicMock(spec=CollectionManager)
    mock_service.deploy_collection_as_loadout.return_value = (4, 10)

    controller = LoadoutController(mock_service, mock_collection_mgr)

    started_events = []
    deployed_events = []

    controller.loadout_deployment_started.connect(started_events.append)
    controller.loadout_deployed.connect(lambda name, d, s: deployed_events.append((name, d, s)))

    controller.deploy_loadout("Mining Fleet")

    assert mock_service.deploy_collection_as_loadout.called
    assert started_events == ["Mining Fleet"]
    assert deployed_events == [("Mining Fleet", 4, 10)]

def test_loadout_controller_bulk_add(qapp):
    mock_service = MagicMock(spec=CharacterService)
    mock_collection_mgr = MagicMock(spec=CollectionManager)

    controller = LoadoutController(mock_service, mock_collection_mgr)

    bulk_events = []
    controller.bulk_add_finished.connect(lambda name, count: bulk_events.append((name, count)))

    chars = [
        Character(name="Char1", url_detail="", image_url=""),
        Character(name="Char2", url_detail="", image_url="")
    ]

    controller.bulk_add_to_collection(chars, "Favorites")

    assert mock_collection_mgr.add_to_collection.call_count == 2
    assert bulk_events == [("Favorites", 2)]
