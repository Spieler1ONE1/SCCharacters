import os
import shutil
import hashlib
import logging
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import requests
from PySide6.QtCore import QObject, Signal, QRunnable, QThreadPool, Slot, QTimer
from PySide6.QtGui import QPixmap, QImage, QPixmapCache

logger = logging.getLogger(__name__)

# 64 MB RAM cache limit for QPixmapCache (limit argument is in Kilobytes)
L1_CACHE_LIMIT_KB = 64 * 1024


class _ThumbnailWorkerSignals(QObject):
    """Signals for communicating decoded QImage from worker threads to main thread."""
    finished = Signal(str, QImage)       # url, decoded QImage
    error = Signal(str, str)             # url, error_message


class _ThumbnailDownloadRunnable(QRunnable):
    """Worker task to download raw bytes and decode to QImage in a secondary thread."""

    def __init__(self, url: str, disk_path: Path, session: requests.Session):
        super().__init__()
        self.url = url
        self.disk_path = disk_path
        self.session = session
        self.signals = _ThumbnailWorkerSignals()

    @Slot()
    def run(self):
        if not self.url:
            self.signals.error.emit(self.url, "Empty URL")
            return

        # Attempt download with retries
        last_error = None
        for attempt in range(3):
            try:
                resp = self.session.get(self.url, timeout=12)
                resp.raise_for_status()
                data = resp.content

                # Decode into thread-safe QImage
                image = QImage()
                if not image.loadFromData(data):
                    raise ValueError("Failed to decode image data into QImage")

                # Save raw bytes to L2 disk cache
                try:
                    self.disk_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(self.disk_path, "wb") as f:
                        f.write(data)
                except OSError as disk_err:
                    logger.warning(f"Failed writing thumbnail to disk cache {self.disk_path}: {disk_err}")

                # Emit decoded QImage to main thread
                self.signals.finished.emit(self.url, image)
                return

            except Exception as e:
                last_error = e

        self.signals.error.emit(self.url, str(last_error))


class AsyncThumbnailCache(QObject):
    """
    Two-tier asynchronous thumbnail cache:
      - L1 (RAM): QPixmapCache with 64 MB limit.
      - L2 (Disk): %LOCALAPPDATA%/SCCharacters/cache/thumbnails indexed by SHA-256 of the URL.
    Background download & decode via QThreadPool, converting to QPixmap only on the GUI thread.
    """
    pixmap_ready = Signal(str, QPixmap)  # url, pixmap
    load_error = Signal(str, str)        # url, error_message

    _instance = None

    def __init__(self, parent: Optional[QObject] = None, max_threads: int = 8):
        super().__init__(parent)
        self.threadpool = QThreadPool(self)
        self.threadpool.setMaxThreadCount(max_threads)

        # Configure L1 Cache
        QPixmapCache.setCacheLimit(L1_CACHE_LIMIT_KB)

        # Configure L2 Cache Path: %LOCALAPPDATA%/SCCharacters/cache/thumbnails
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            self.disk_cache_dir = Path(local_app_data) / "SCCharacters" / "cache" / "thumbnails"
        else:
            from PySide6.QtCore import QStandardPaths
            cache_base = Path(QStandardPaths.writableLocation(QStandardPaths.CacheLocation))
            self.disk_cache_dir = cache_base / "SCCharacters" / "cache" / "thumbnails"

        self.disk_cache_dir.mkdir(parents=True, exist_ok=True)

        # Shared HTTP session
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) BioMetrics/2.4.0 (Star Citizen Tool)"
        })

        # Pending callbacks map: url -> list of (callback, error_callback)
        self._pending_callbacks: Dict[str, List[Tuple[Optional[Callable[[QPixmap], None]], Optional[Callable[[str], None]]]]] = {}

    @classmethod
    def get_instance(cls) -> "AsyncThumbnailCache":
        """Singleton accessor."""
        if cls._instance is None:
            cls._instance = AsyncThumbnailCache()
        return cls._instance

    def _url_to_sha256(self, url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()

    def _get_l2_path(self, url: str) -> Path:
        sha = self._url_to_sha256(url)
        return self.disk_cache_dir / f"{sha}.png"

    def get_cached_pixmap(self, url: str) -> Optional[QPixmap]:
        """
        Synchronously checks L1 (RAM) then L2 (Disk) cache.
        Returns QPixmap if found, or None if not cached.
        """
        if not url:
            return None

        sha = self._url_to_sha256(url)

        # Check L1 (RAM)
        cached_pixmap = QPixmapCache.find(sha)
        if cached_pixmap and not cached_pixmap.isNull():
            return cached_pixmap

        # Check L2 (Disk)
        disk_path = self._get_l2_path(url)
        if disk_path.exists() and disk_path.is_file():
            image = QImage()
            if image.load(str(disk_path)):
                pixmap = QPixmap.fromImage(image)
                if not pixmap.isNull():
                    # Populate L1
                    QPixmapCache.insert(sha, pixmap)
                    return pixmap

        return None

    def load_thumbnail(
        self,
        url: str,
        callback: Optional[Callable[[QPixmap], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> None:
        """
        Asynchronously fetches and decodes a thumbnail.
        If already in L1 or L2 cache, triggers callback immediately.
        Otherwise downloads and decodes in background without blocking the UI.
        """
        if not url:
            if error_callback:
                error_callback("Empty URL provided")
            self.load_error.emit(url, "Empty URL provided")
            return

        # 1. Check L1 / L2 sync hit
        cached = self.get_cached_pixmap(url)
        if cached is not None:
            if callback:
                # Trigger callback
                callback(cached)
            self.pixmap_ready.emit(url, cached)
            return

        # 2. Check if already downloading this URL
        is_already_queued = url in self._pending_callbacks
        self._pending_callbacks.setdefault(url, []).append((callback, error_callback))

        if is_already_queued:
            # Task already in flight, callbacks registered
            return

        # 3. Dispatch worker to thread pool
        disk_path = self._get_l2_path(url)
        worker = _ThumbnailDownloadRunnable(url, disk_path, self.session)
        worker.signals.finished.connect(self._on_worker_finished)
        worker.signals.error.connect(self._on_worker_error)
        self.threadpool.start(worker)

    @Slot(str, QImage)
    def _on_worker_finished(self, url: str, qimage: QImage):
        """Called on main GUI thread when worker decodes image."""
        sha = self._url_to_sha256(url)
        pixmap = QPixmap.fromImage(qimage)

        # Store in L1 RAM Cache
        if not pixmap.isNull():
            QPixmapCache.insert(sha, pixmap)

        # Notify callbacks
        callbacks = self._pending_callbacks.pop(url, [])
        for cb, _ in callbacks:
            if cb:
                try:
                    cb(pixmap)
                except Exception as e:
                    logger.error(f"Error in thumbnail callback for {url}: {e}")

        self.pixmap_ready.emit(url, pixmap)

    @Slot(str, str)
    def _on_worker_error(self, url: str, error_msg: str):
        """Called on main GUI thread when worker fails."""
        callbacks = self._pending_callbacks.pop(url, [])
        for _, err_cb in callbacks:
            if err_cb:
                try:
                    err_cb(error_msg)
                except Exception as e:
                    logger.error(f"Error in thumbnail error_callback for {url}: {e}")

        self.load_error.emit(url, error_msg)

    def clear_cache(self, clear_disk: bool = True, clear_ram: bool = True) -> None:
        """Purges L1 (RAM) and/or L2 (Disk) thumbnail caches."""
        if clear_ram:
            QPixmapCache.clear()
            logger.info("L1 QPixmapCache cleared.")

        if clear_disk and self.disk_cache_dir.exists():
            try:
                for file_path in self.disk_cache_dir.glob("*.png"):
                    try:
                        file_path.unlink()
                    except OSError:
                        pass
                logger.info(f"L2 disk cache cleared at {self.disk_cache_dir}")
            except Exception as e:
                logger.error(f"Failed clearing L2 disk cache: {e}")

    def get_disk_cache_size(self) -> int:
        """Returns total size of disk cache files in bytes."""
        total_bytes = 0
        if self.disk_cache_dir.exists():
            for p in self.disk_cache_dir.glob("*.png"):
                try:
                    total_bytes += p.stat().st_size
                except OSError:
                    pass
        return total_bytes

    def get_disk_cache_size_str(self) -> str:
        """Returns human-readable string of cache size."""
        b = self.get_disk_cache_size()
        if b < 1024:
            return f"{b} B"
        elif b < 1024 * 1024:
            return f"{b / 1024:.1f} KB"
        else:
            return f"{b / (1024 * 1024):.1f} MB"
