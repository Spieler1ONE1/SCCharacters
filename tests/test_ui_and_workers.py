import pytest
from unittest.mock import MagicMock
from src.core.workers import InstalledCharactersWorker, EnrichMetadataWorker
from src.core.models import Character
from src.core.config_manager import ConfigManager

def test_create_tab_lazy_loading(qapp, tmp_path):
    pytest.importorskip("PySide6.QtWebEngineWidgets")
    from src.ui.tabs.create_tab import CreateTab

    mock_config = MagicMock(spec=ConfigManager)
    mock_config.config = {"theme": "dark"}
    mock_config.get_game_path.return_value = str(tmp_path)

    tab = CreateTab(mock_config)
    try:
        # Before interaction / show, WebEngine should NOT be loaded
        assert tab._is_loaded is False
        assert tab.webview is None
        assert not tab.placeholder.isHidden()

        # When ensure_loaded is called
        tab.ensure_loaded()

        assert tab._is_loaded is True
        assert tab.webview is not None
        assert tab.placeholder.isHidden()
    finally:
        # WebEngine widgets must be destroyed deterministically, otherwise
        # pending Chromium events during GC can crash the Qt event loop.
        tab.close()
        tab.deleteLater()
        qapp.processEvents()

def test_installed_characters_worker_fast_local_scan(tmp_path):
    game_dir = tmp_path / "CustomCharacters"
    game_dir.mkdir()

    # Create dummy .chf file without .json metadata
    (game_dir / "SoloPilot.chf").write_text("binary content")

    worker = InstalledCharactersWorker(str(game_dir))
    results = []
    worker.signals.result.connect(results.append)

    worker.run()

    assert len(results) == 1
    chars = results[0]
    assert len(chars) == 1
    char = chars[0]
    assert char.name == "SoloPilot"
    assert char.author == "Local"
    assert "Local Preset" in char.tags

def test_enrich_metadata_worker(tmp_path):
    game_dir = tmp_path / "CustomCharacters"
    game_dir.mkdir()

    char = Character(name="Hero", url_detail="", image_url="", local_filename="Hero.chf")

    mock_scraper = MagicMock()
    matched_char = Character(
        name="Hero",
        url_detail="https://test.com/char/1",
        image_url="https://test.com/img.png",
        author="StarCitizenCreator",
        tags=["Cool", "Male"]
    )
    mock_scraper.get_character_list.return_value = ([matched_char], False)

    worker = EnrichMetadataWorker(str(game_dir), [char], scraper=mock_scraper)
    enriched_results = []
    worker.signals.result.connect(enriched_results.append)

    worker.run()

    assert len(enriched_results) == 1
    assert len(enriched_results[0]) == 1
    enriched = enriched_results[0][0]
    assert enriched.author == "StarCitizenCreator"
    assert enriched.image_url == "https://test.com/img.png"
    assert (game_dir / "Hero.json").exists()
