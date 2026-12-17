import os
import shutil
from pathlib import Path
import pytest

from src.core.chf_inspector import ChfInspector, ChfMetadata, MIN_CHF_SIZE_BYTES
from src.core.env_sync import EnvironmentSynchronizer, SyncReport
from src.core.fleet_collections import FleetCollectionsManager, CharacterProfileEntry
from src.services.uri_protocol import UriProtocolHandler


# Helper to create a valid dummy Star Citizen .chf binary file
def create_dummy_chf(path: Path, size: int = 4096, seed_byte: int = 0xAA) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Generate deterministic pseudo-binary data (non-null, non-HTML)
    content = bytes([(seed_byte + i) % 254 + 1 for i in range(size)])
    with open(path, "wb") as f:
        f.write(content)
    return path


class TestChfInspector:
    def test_valid_chf_inspection(self, tmp_path):
        file_path = tmp_path / "valid_character.chf"
        create_dummy_chf(file_path, size=4096, seed_byte=0x42)

        meta = ChfInspector.inspect(file_path)
        assert meta.is_valid is True
        assert meta.filename == "valid_character.chf"
        assert meta.file_size == 4096
        assert len(meta.sha256) == 64
        assert len(meta.header_hex) == 32  # 16 bytes in hex
        assert meta.validation_error is None
        assert ChfInspector.is_valid_chf(file_path) is True

    def test_reject_too_small_file(self, tmp_path):
        file_path = tmp_path / "tiny.chf"
        create_dummy_chf(file_path, size=100)

        meta = ChfInspector.inspect(file_path)
        assert meta.is_valid is False
        assert "too small" in meta.validation_error.lower()

    def test_reject_null_bytes(self, tmp_path):
        file_path = tmp_path / "corrupt_nulls.chf"
        with open(file_path, "wb") as f:
            f.write(b"\x00" * 4096)

        meta = ChfInspector.inspect(file_path)
        assert meta.is_valid is False
        assert "null" in meta.validation_error.lower()

    def test_reject_html_error_downloads(self, tmp_path):
        # 1. <!DOCTYPE html>
        html_file = tmp_path / "error_404.chf"
        html_content = b"<!DOCTYPE html><html><body>Error 404 Not Found</body></html>" + (b" " * 500)
        with open(html_file, "wb") as f:
            f.write(html_content)

        meta = ChfInspector.inspect(html_file)
        assert meta.is_valid is False
        assert "html" in meta.validation_error.lower()

        # 2. JSON response
        json_file = tmp_path / "api_error.chf"
        json_content = b'{"error": "Unauthorized", "code": 401}' + (b" " * 500)
        with open(json_file, "wb") as f:
            f.write(json_content)

        meta_json = ChfInspector.inspect(json_file)
        assert meta_json.is_valid is False
        assert "json" in meta_json.validation_error.lower()

    def test_reject_invalid_extension(self, tmp_path):
        file_path = tmp_path / "character.txt"
        create_dummy_chf(file_path, size=4096)

        meta = ChfInspector.inspect(file_path)
        assert meta.is_valid is False
        assert "extension" in meta.validation_error.lower()

    def test_find_duplicates(self, tmp_path):
        # Create identical binary presets with different names
        char1 = tmp_path / "original.chf"
        char2 = tmp_path / "copy_renamed.chf"
        char3 = tmp_path / "unique_face.chf"

        create_dummy_chf(char1, size=4096, seed_byte=0x10)
        shutil.copy2(char1, char2)
        create_dummy_chf(char3, size=4096, seed_byte=0x99)

        dupes = ChfInspector.find_duplicates(tmp_path)
        assert len(dupes) == 1
        sha = list(dupes.keys())[0]
        duplicate_files = [p.name for p in dupes[sha]]
        assert "original.chf" in duplicate_files
        assert "copy_renamed.chf" in duplicate_files
        assert "unique_face.chf" not in duplicate_files


class TestEnvironmentSynchronizer:
    def test_multi_env_sync_and_deduplication(self, tmp_path):
        # Setup mock Star Citizen tree
        live_dir = tmp_path / "LIVE" / "user" / "client" / "0" / "CustomCharacters"
        ptu_dir = tmp_path / "PTU" / "user" / "client" / "0" / "CustomCharacters"
        eptu_dir = tmp_path / "EPTU" / "user" / "client" / "0" / "CustomCharacters"

        live_dir.mkdir(parents=True)
        ptu_dir.mkdir(parents=True)
        eptu_dir.mkdir(parents=True)

        # Place 2 characters in LIVE
        c1 = create_dummy_chf(live_dir / "hero1.chf", seed_byte=0x01)
        c2 = create_dummy_chf(live_dir / "hero2.chf", seed_byte=0x02)

        sync = EnvironmentSynchronizer(sc_root_path=tmp_path)
        envs = sync.detect_environments()
        assert "LIVE" in envs
        assert "PTU" in envs
        assert "EPTU" in envs

        # First sync: files should be copied to both PTU and EPTU
        report1 = sync.sync_environments(source_env="LIVE")
        assert report1.total_copied == 4  # 2 files * 2 target environments
        assert report1.total_skipped == 0
        assert (ptu_dir / "hero1.chf").exists()
        assert (eptu_dir / "hero2.chf").exists()

        # Second sync: identical SHA-256 files must be SKIPPED without rewriting
        report2 = sync.sync_environments(source_env="LIVE")
        assert report2.total_copied == 0
        assert report2.total_skipped == 4


class TestFleetCollectionsManager:
    def test_persistence_and_atomic_writes(self, tmp_path):
        storage_file = tmp_path / "test_fleet_profiles.json"
        mgr = FleetCollectionsManager(storage_path=storage_file)

        dummy_sha = "abc1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef"
        mgr.set_favorite(dummy_sha, True, name="Commander Shepard")
        mgr.add_tag(dummy_sha, "UEE")
        mgr.add_tag(dummy_sha, "Militar")
        mgr.set_notes(dummy_sha, "Main squadron leader profile.")

        # Reopen from disk to verify atomic persistence
        mgr2 = FleetCollectionsManager(storage_path=storage_file)
        assert mgr2.is_favorite(dummy_sha) is True
        tags = mgr2.get_tags(dummy_sha)
        assert "UEE" in tags
        assert "Militar" in tags
        assert mgr2.get_notes(dummy_sha) == "Main squadron leader profile."

    def test_combined_profile_filtering(self, tmp_path):
        mgr = FleetCollectionsManager(storage_path=tmp_path / "filter_test.json")

        p1 = CharacterProfileEntry(
            sha256="sha1",
            favorite=True,
            tags=["UEE", "Piloto"],
            notes="Fast interceptor",
            character_name="Ace"
        )
        p2 = CharacterProfileEntry(
            sha256="sha2",
            favorite=False,
            tags=["Pirata", "Casual"],
            notes="Smuggler",
            character_name="Shadow"
        )
        p3 = CharacterProfileEntry(
            sha256="sha3",
            favorite=True,
            tags=["Médico"],
            notes="Apollo medic",
            character_name="Doc"
        )

        all_profiles = [p1, p2, p3]

        # 1. Filter only favorites (must sort favorites first)
        favs = mgr.filter_profiles(all_profiles, only_favorites=True)
        assert len(favs) == 2
        assert [p.character_name for p in favs] == ["Ace", "Doc"]

        # 2. Filter by tag
        pirates = mgr.filter_profiles(all_profiles, required_tag="Pirata")
        assert len(pirates) == 1
        assert pirates[0].character_name == "Shadow"

        # 3. Filter by search query in notes
        smugglers = mgr.filter_profiles(all_profiles, search_query="smuggler")
        assert len(smugglers) == 1
        assert smugglers[0].character_name == "Shadow"


class TestUriProtocolHandler:
    def test_parse_valid_biometrics_uri(self):
        uri = (
            "biometrics://install?url=https%3A%2F%2Fstar-citizen-characters.com%2Fpresets%2Fface1.chf"
            "&name=Ace%20Pilot&env=PTU"
        )
        data = UriProtocolHandler.parse_uri(uri)
        assert data is not None
        assert data["action"] == "install"
        assert data["url"] == "https://star-citizen-characters.com/presets/face1.chf"
        assert data["name"] == "Ace Pilot"
        assert data["filename"] == "Ace Pilot.chf"
        assert data["env"] == "PTU"

    def test_sanitize_filename_prevents_path_traversal(self):
        # Attack vectors attempting to write outside CustomCharacters
        dangerous_names = [
            "../../Windows/System32/evil.chf",
            r"..\..\Program Files\virus.exe",
            "../../../etc/passwd",
            'char<>:"/\\|?*name',
        ]
        for bad_name in dangerous_names:
            clean = UriProtocolHandler.sanitize_filename(bad_name)
            assert ".." not in clean
            assert "/" not in clean
            assert "\\" not in clean
            assert ":" not in clean
            assert clean.endswith(".chf")
