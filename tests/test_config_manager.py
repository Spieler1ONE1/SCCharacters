import json
from pathlib import Path

from src.core.config_manager import ConfigManager


def make_manager(tmp_path, monkeypatch, auto_detect=None):
    config_dir = tmp_path / "config"
    monkeypatch.setattr(
        "src.core.config_manager.QStandardPaths.writableLocation",
        lambda _location: str(config_dir),
    )
    # Keep tests hermetic: never depend on whether Star Citizen is installed on the host.
    monkeypatch.setattr(ConfigManager, "auto_detect_path", lambda self: auto_detect)
    return ConfigManager()


def test_loads_default_values(tmp_path, monkeypatch):
    manager = make_manager(tmp_path, monkeypatch)

    assert manager.config["theme"] == "dark"
    assert manager.config["language"] == "es"
    assert manager.config["sound_enabled"] is True
    assert manager.get_game_path() == manager.DEFAULT_GAME_PATH


def test_uses_auto_detected_path_when_available(tmp_path, monkeypatch):
    detected = str(
        tmp_path / "StarCitizen" / "LIVE" / "USER" / "Client" / "0" / "CustomCharacters"
    )
    # Hermetic: force the default path to be missing on any host.
    monkeypatch.setattr(ConfigManager, "DEFAULT_GAME_PATH", str(tmp_path / "missing"))

    manager = make_manager(tmp_path, monkeypatch, auto_detect=detected)

    assert manager.get_game_path() == detected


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


def test_partial_config_is_merged_with_defaults(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "config.json").write_text(
        json.dumps({"theme": "light"}), encoding="utf-8"
    )

    manager = make_manager(tmp_path, monkeypatch)

    assert manager.config["theme"] == "light"
    assert manager.config["language"] == "es"
    assert manager.config["sound_enabled"] is True


def test_invalid_json_falls_back_to_defaults_and_keeps_backup(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    config_file = config_dir / "config.json"
    config_file.write_text("{not valid json", encoding="utf-8")

    manager = make_manager(tmp_path, monkeypatch)

    assert manager.config["theme"] == "dark"
    assert Path(str(config_file) + ".bak").exists()


def test_non_dict_config_falls_back_to_defaults(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "config.json").write_text(json.dumps([1, 2, 3]), encoding="utf-8")

    manager = make_manager(tmp_path, monkeypatch)

    assert manager.config["theme"] == "dark"
    assert manager.get_favorites() == []


def test_non_ascii_values_roundtrip(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "config.json").write_text(
        json.dumps({"favorites": ["Ñoño Estévez"]}, ensure_ascii=False),
        encoding="utf-8",
    )

    manager = make_manager(tmp_path, monkeypatch)
    assert manager.get_favorites() == ["Ñoño Estévez"]

    manager.save_config()
    reloaded = make_manager(tmp_path, monkeypatch)
    assert reloaded.get_favorites() == ["Ñoño Estévez"]


def test_null_game_path_falls_back_to_default(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "config.json").write_text(
        json.dumps({"game_path": None}), encoding="utf-8"
    )

    manager = make_manager(tmp_path, monkeypatch)

    assert manager.get_game_path() == manager.DEFAULT_GAME_PATH


def test_failed_save_preserves_previous_config(tmp_path, monkeypatch):
    manager = make_manager(tmp_path, monkeypatch)
    manager.set_game_path(str(tmp_path / "first"))
    config_file = Path(manager.config_file)
    original = config_file.read_text(encoding="utf-8")

    def broken_replace(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("src.core.config_manager.os.replace", broken_replace)
    manager.config["theme"] = "light"
    manager.save_config()

    assert config_file.read_text(encoding="utf-8") == original
    assert not Path(manager.config_file + ".tmp").exists()
