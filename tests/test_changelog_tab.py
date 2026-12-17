import base64
from unittest.mock import MagicMock

from src.ui.tabs.changelog_tab import ImageEmbedWorker, resolve_images


class TestResolveImages:
    def test_replaces_cached_images(self):
        html = '<p><img src="https://example.com/a.png"></p>'
        cache = {"https://example.com/a.png": "data:image/png;base64,AAAA"}

        resolved, pending = resolve_images(html, cache)

        assert 'src="data:image/png;base64,AAAA"' in resolved
        assert pending == []

    def test_collects_uncached_images_once(self):
        html = (
            '<img src="https://example.com/a.png">'
            '<img src="https://example.com/a.png">'
            '<img src="https://example.com/b.png">'
        )

        _, pending = resolve_images(html, {})

        assert pending == ["https://example.com/a.png", "https://example.com/b.png"]

    def test_leaves_local_and_failed_sources_untouched(self):
        html = '<img src="assets/local.png"><img src="https://example.com/broken.png">'
        cache = {"https://example.com/broken.png": ""}  # failed download cached

        resolved, pending = resolve_images(html, cache)

        assert 'src="assets/local.png"' in resolved
        assert 'src="https://example.com/broken.png"' in resolved
        assert pending == []


class TestImageEmbedWorker:
    def test_emits_data_uri_for_downloaded_image(self, monkeypatch):
        response = MagicMock(
            status_code=200,
            content=b"\x89PNG",
            headers={"Content-Type": "image/png"},
        )
        monkeypatch.setattr(
            "src.ui.tabs.changelog_tab.requests.get", lambda *a, **k: response
        )

        worker = ImageEmbedWorker(["https://example.com/a.png"])
        results = []
        worker.image_ready.connect(lambda url, data: results.append((url, data)))
        worker.run()

        expected = "data:image/png;base64," + base64.b64encode(b"\x89PNG").decode()
        assert results == [("https://example.com/a.png", expected)]

    def test_emits_empty_string_on_failure(self, monkeypatch):
        def boom(*args, **kwargs):
            raise ConnectionError("offline")

        monkeypatch.setattr("src.ui.tabs.changelog_tab.requests.get", boom)

        worker = ImageEmbedWorker(["https://example.com/a.png"])
        results = []
        worker.image_ready.connect(lambda url, data: results.append((url, data)))
        worker.run()

        assert results == [("https://example.com/a.png", "")]


def test_display_release_defers_image_download(qapp, monkeypatch):
    from src.ui.tabs.changelog_tab import ChangelogTab, TranslationWorker

    # Keep the test offline and deterministic: no auto-load, no translator thread.
    monkeypatch.setattr(ChangelogTab, "load_data", lambda self: None)
    monkeypatch.setattr(TranslationWorker, "start", lambda self: None)
    started = []
    monkeypatch.setattr(ImageEmbedWorker, "start", lambda self: started.append(self.urls))

    tab = ChangelogTab(current_version="2.4.0")
    try:
        release = {
            "tag_name": "v2.4.0",
            "body": "![img](https://example.com/a.png)",
            "published_at": "2026-01-01T00:00:00Z",
        }
        tab.display_release(release)

        assert started == [["https://example.com/a.png"]]
        # The data URI is not embedded until the worker delivers it.
        assert "https://example.com/a.png" in tab.content_area.toHtml()
    finally:
        tab.close()
        tab.deleteLater()
        qapp.processEvents()
