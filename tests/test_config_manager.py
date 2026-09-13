import json
from pathlib import Path

from src.core.config_manager import ConfigManager


def make_manager(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    monkeypatch.setattr(
        "src.core.config_manager.QStandardPaths.writableLocation",
        lambda _location: str(config_dir),
    )
    return ConfigManager()


def test_loads_default_values(tmp_path, monkeypatch):
    manager = make_manager(tmp_path, monkeypatch)

    assert manager.config["theme"] == "dark"
    assert manager.config["language"] == "es"
    assert manager.config["sound_enabled"] is True
    assert manager.get_game_path() == manager.DEFAULT_GAME_PATH


def test_saves_and_reads_configuration(tmp_path, monkeypatch):
    manager = make_manager(tmp_path, monkeypatch)
    manager.set_game_path(str(tmp_path / "CustomCharacters"))
    manager.config["theme"] = "light"
    manager.save_config()

    reloaded = make_manager(tmp_path, monkeypatch)
    assert reloaded.get_game_path() == str(tmp_path / "CustomCharacters")
    assert reloaded.config["theme"] == "light"
    assert json.loads(Path(reloaded.config_file).read_text())["theme"] == "light"


def test_validates_game_paths(tmp_path, monkeypatch):
    manager = make_manager(tmp_path, monkeypatch)
    valid_path = tmp_path / "CustomCharacters"
    valid_path.mkdir()
    manager.set_game_path(str(valid_path))
    assert manager.validate_path() is True

    file_path = tmp_path / "not-a-directory"
    file_path.write_text("data")
    manager.set_game_path(str(file_path))
    assert manager.validate_path() is False

    parent = tmp_path / "new-game" / "USER" / "Client" / "0"
    parent.mkdir(parents=True)
    manager.set_game_path(str(parent / "CustomCharacters"))
    assert manager.validate_path() is True
    assert (parent / "CustomCharacters").is_dir()
