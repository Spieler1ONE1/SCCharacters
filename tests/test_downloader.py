import json

from src.core.downloader import Downloader
from src.core.models import Character


def downloader():
    return Downloader.__new__(Downloader)


def test_get_filename_sanitizes_character_name():
    character = Character(
        name='A:/ strange*name? "pilot"',
        author="Author",
        url_detail="",
        image_url="",
    )

    assert downloader()._get_filename(character) == "A strangename pilot.chf"


def test_get_unique_path_prevents_collisions(tmp_path):
    (tmp_path / "Alice.chf").write_text("one")
    (tmp_path / "Alice_1.chf").write_text("two")

    path = downloader()._get_unique_path(str(tmp_path), "Alice.chf")

    assert path == str(tmp_path / "Alice_2.chf")


def test_find_existing_character_by_url_and_metadata(tmp_path):
    (tmp_path / "Alice.chf").write_text("character")
    (tmp_path / "Alice.json").write_text(
        json.dumps(
            {
                "name": "Alice",
                "author": "Author",
                "download_url": "https://example.test/alice.chf",
            }
        )
    )
    target = Character(
        name="Alice",
        author="Author",
        url_detail="",
        image_url="",
        download_url="https://example.test/alice.chf",
    )

    assert downloader()._find_existing_character(str(tmp_path), target) == "Alice.chf"

    target.download_url = "https://example.test/other.chf"
    assert downloader()._find_existing_character(str(tmp_path), target) == "Alice.chf"
