import os
import shutil
import logging
from typing import Optional, Callable
from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtGui import QPixmap, QColor
from src.services.thumbnail_cache import AsyncThumbnailCache

logger = logging.getLogger(__name__)


class ImageLoaderSignals(QObject):
    finished = Signal(QPixmap)
    error = Signal(str)


class ImageLoader:
    """
    High-performance image loader powered by AsyncThumbnailCache:
      - L1: In-memory QPixmapCache (64 MB)
      - L2: Persistent disk cache at %LOCALAPPDATA%/SCCharacters/cache/thumbnails
      - Threaded decoding to QImage in worker thread, converting to QPixmap on GUI thread.
    """

    def __init__(self):
        self._cache = AsyncThumbnailCache.get_instance()
        self.cache_dir = str(self._cache.disk_cache_dir)

    def load_image(
        self,
        url: str,
        callback: Callable[[QPixmap], None],
        error_callback: Optional[Callable[[str], None]] = None,
    ):
        """Asynchronously loads an image via two-tier AsyncThumbnailCache."""
        self._cache.load_thumbnail(url, callback=callback, error_callback=error_callback)

    def clear_cache(self):
        """Purges both RAM and Disk thumbnail caches."""
        self._cache.clear_cache(clear_disk=True, clear_ram=True)

    @staticmethod
    def get_average_color(pixmap: QPixmap) -> str:
        """
        Returns the hex string of the average color of the pixmap.
        Uses 1x1 scaling for extreme performance.
        """
        if pixmap.isNull():
            return "#000000"

        image = pixmap.toImage()
        small = image.scaled(1, 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        color = QColor(small.pixelColor(0, 0))
        return color.name()
