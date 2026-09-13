import json

from src.core.collection_manager import CollectionManager


def test_create_delete_and_rename_collections(tmp_path):
    manager = CollectionManager(str(tmp_path))

    assert manager.create_collection("Favorites") is True
    assert manager.create_collection("Favorites") is False
    assert manager.rename_collection("Favorites", "Best") is True
    assert manager.get_all_collections() == ["Best"]
    manager.delete_collection("Best")
    assert manager.get_all_collections() == []


def test_assigns_and_unassigns_characters(tmp_path):
    manager = CollectionManager(str(tmp_path))
    manager.create_collection("Favorites")

    manager.add_to_collection("Favorites", "Alice")
    manager.add_to_collection("Favorites", "Alice")
    assert manager.get_character_collections("Alice") == ["Favorites"]

    manager.remove_from_collection("Favorites", "Alice")
    assert manager.get_character_collections("Alice") == []


def test_persists_collections_json(tmp_path):
    manager = CollectionManager(str(tmp_path))
    manager.create_collection("Favorites")
    manager.add_to_collection("Favorites", "Alice")

    data = json.loads((tmp_path / "collections.json").read_text())
    assert data == {"Favorites": ["Alice"]}

    reloaded = CollectionManager(str(tmp_path))
    assert reloaded.get_character_collections("Alice") == ["Favorites"]
