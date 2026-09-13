import os
import time
import logging
from typing import List, Optional, Callable, Dict, Any
from PySide6.QtCore import QRunnable, QObject, Signal, Slot, QUrl

from src.core.models import Character
from src.core.scraper import Scraper
from src.core.downloader import Downloader

logger = logging.getLogger(__name__)

class WorkerSignals(QObject):
    """
    Defines the signals available from a running worker thread.
    Supported signals:
        finished: No data
        result: object data returned from processing
        error: str error message
        progress: str progress message or int progress value
    """
    finished = Signal()
    result = Signal(object)
    error = Signal(str)
    progress = Signal(str)

class BaseWorker(QRunnable):
    """
    Abstract base worker for handling threaded tasks with standard signals.
    """
    def __init__(self):
        super().__init__()
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        pass

class ScraperWorker(BaseWorker):
    """
    Worker to fetch characters from the web via Scraper.
    order_by: optional "latest", "like", or "download" — uses star-citizen-heads API server-side ordering.
    """
    def __init__(
        self,
        scraper: Scraper,
        start_page: int = 1,
        pages_to_fetch: int = 1,
        search_query: Optional[str] = None,
        order_by: Optional[str] = None,
    ):
        super().__init__()
        self.scraper = scraper
        self.start_page = start_page
        self.pages_to_fetch = pages_to_fetch
        self.search_query = search_query
        self.order_by = order_by

    @Slot()
    def run(self):
        try:
            if self.pages_to_fetch == 1:
                chars, has_next = self.scraper.get_character_list(
                    page=self.start_page,
                    search_query=self.search_query,
                    order_by=self.order_by,
                )
                self.signals.result.emit((chars, has_next))
                self.signals.finished.emit()
            else:
                from concurrent.futures import ThreadPoolExecutor, as_completed

                all_characters = []
                pages = range(self.start_page, self.start_page + self.pages_to_fetch)
                results_map = {}

                with ThreadPoolExecutor(max_workers=min(10, self.pages_to_fetch)) as executor:
                    future_to_page = {
                        executor.submit(
                            self.scraper.get_character_list,
                            page=p,
                            search_query=self.search_query,
                            order_by=self.order_by,
                        ): p
                        for p in pages
                    }

                    for future in as_completed(future_to_page):
                        page = future_to_page[future]
                        try:
                            chars, has_next = future.result()
                            if chars:
                                results_map[page] = (chars, has_next)
                        except Exception as e:
                            logger.error(f"Error fetching page {page}: {e}")

                for p in sorted(results_map.keys()):
                    all_characters.extend(results_map[p][0])
                last_page = self.start_page + self.pages_to_fetch - 1
                has_next = results_map[last_page][1] if last_page in results_map else False

                self.signals.result.emit((all_characters, has_next))
                self.signals.finished.emit()
                
        except Exception as e:
            logger.error(f"ScraperWorker error: {e}")
            self.signals.error.emit(str(e))

class RandomCharactersWorker(BaseWorker):
    """Fetches random characters from the API for the roulette (GET /api/heads/random)."""
    def __init__(self, scraper: Scraper, count: int = 20):
        super().__init__()
        self.scraper = scraper
        self.count = max(2, min(50, count))

    @Slot()
    def run(self):
        try:
            characters = self.scraper.get_random_characters(self.count)
            self.signals.result.emit(characters)
            self.signals.finished.emit()
        except Exception as e:
            logger.error(f"RandomCharactersWorker error: {e}")
            self.signals.error.emit(str(e))

class InstallWorker(BaseWorker):
    """
    Worker to install a specific character.
    """
    def __init__(self, downloader: Downloader, character: Character):
        super().__init__()
        self.downloader = downloader
        self.character = character
        
    @Slot()
    def run(self):
        try:
            success = self.downloader.install_character(self.character)
            if success:
                self.signals.result.emit([self.character]) # Return list for consistency if needed or just the char
            else:
                self.signals.error.emit(f"Failed to install {self.character.name}")
            self.signals.finished.emit()
        except Exception as e:
            logger.error(f"InstallWorker error: {e}")
            self.signals.error.emit(str(e))

class InstalledCharactersWorker(BaseWorker):
    """
    Worker to scan the local directory for installed characters.
    """
    def __init__(self, game_path: str):
        super().__init__()
        self.game_path = game_path
        
    @Slot()
    def run(self):
        try:
            if not os.path.exists(self.game_path):
                self.signals.result.emit([])
                self.signals.finished.emit()
                return

            files = [f for f in os.listdir(self.game_path) if f.lower().endswith('.chf')]
            files.sort()
            
            chars = []
            self.scraper = Scraper() # Initialize scraper for potential metadata recovery
            
            # Helper to process a single file (extracted for threading)
            def process_file_metadata(f):
                try:
                    name = os.path.splitext(f)[0]
                    file_full_path = os.path.join(self.game_path, f)
                    json_path = os.path.join(self.game_path, f"{name}.json")
                    thumb_path = os.path.join(self.game_path, f"{name}_thumb.jpg")
                    
                    mtime = os.path.getmtime(file_full_path)
                    
                    # Check for custom thumbnail
                    image_url = ""
                    if os.path.exists(thumb_path):
                         # Convert to file URI
                         image_url = QUrl.fromLocalFile(thumb_path).toString()

                    char_data = {
                        "name": name,
                        "url_detail": "",
                        "image_url": image_url,
                        "author": "Local",
                        "author_image": "",
                        "download_url": None,
                        "status": "installed",
                        "install_date": mtime,
                        "tags": [],
                        "downloads": 0,
                        "likes": 0,
                        "created_at": "",
                        "local_filename": f
                    }
                    
                    # Try to load richer metadata if available
                    if os.path.exists(json_path):
                        try:
                            import json
                            with open(json_path, 'r') as jf:
                                metadata = json.load(jf)
                                # Update but preserve local status
                                char_data.update(metadata)
                                char_data["status"] = "installed"
                                char_data["local_filename"] = f 
                                
                                # Clean up extra keys that are not in dataclass
                                valid_keys = {'name', 'url_detail', 'image_url', 'author', 'author_image', 'download_url', 'status', 'install_date', 'tags', 'downloads', 'likes', 'created_at', 'local_filename'}
                                keys_to_remove = [k for k in char_data if k not in valid_keys]
                                for k in keys_to_remove:
                                    del char_data[k]
                        except Exception:
                            pass # Ignore malformed json
                    else:
                        # Instant local metadata: do not block directory scan with synchronous network scraping
                        char_data["author"] = "Local"
                        char_data["tags"] = ["Local Preset"]
                    
                    return Character(**char_data)
                except Exception as e:
                    logger.error(f"Error processing file {f}: {e}")
                    return None

            # Use ThreadPoolExecutor to process files in parallel
            from concurrent.futures import ThreadPoolExecutor, as_completed
            
            # Limit workers to avoid spamming the API too hard but speed up local reads
            # PERFORMANCE: Increased to 10 for SSD optimization
            max_workers = 10
            
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # Submit all tasks
                future_to_file = {executor.submit(process_file_metadata, f): f for f in files}
                
                # Collect results
                for future in as_completed(future_to_file):
                    result = future.result()
                    if result:
                        chars.append(result)
            
            # Sort chars by name (or install date?) - keeping mostly original sort order is hard with as_completed
            # So let's sort explicitly by name at the end
            chars.sort(key=lambda c: c.name.lower())

            self.signals.result.emit(chars)
            self.signals.finished.emit()
            
        except Exception as e:
            logger.error(f"InstalledCharactersWorker error: {e}")
            self.signals.error.emit(str(e))

class EnrichMetadataWorker(BaseWorker):
    """
    Worker to enrich local characters lacking metadata by querying the online API
    in the background without freezing or delaying the local file scan.
    """
    def __init__(self, game_path: str, characters: List[Character], scraper: Optional[Scraper] = None):
        super().__init__()
        self.game_path = game_path
        self.characters = [c for c in characters if not c.url_detail and not c.image_url]
        self.scraper = scraper or Scraper()

    @Slot()
    def run(self):
        try:
            enriched = []
            for char in self.characters:
                try:
                    search_name = char.name.replace("_", " ").strip()
                    found_chars, _ = self.scraper.get_character_list(page=1, search_query=search_name)
                    if found_chars:
                        match = found_chars[0]
                        char.image_url = match.image_url
                        char.author = match.author
                        char.author_image = match.author_image
                        char.url_detail = match.url_detail
                        char.tags = match.tags or ["Local Preset"]
                        char.downloads = match.downloads
                        char.likes = match.likes
                        char.created_at = match.created_at

                        stem = os.path.splitext(char.local_filename or f"{char.name}.chf")[0]
                        json_path = os.path.join(self.game_path, f"{stem}.json")
                        try:
                            import json
                            metadata = {
                                "name": char.name,
                                "author": char.author,
                                "author_image": char.author_image,
                                "url_detail": char.url_detail,
                                "image_url": char.image_url,
                                "download_url": char.download_url,
                                "tags": char.tags,
                                "downloads": char.downloads,
                                "likes": char.likes,
                                "created_at": char.created_at,
                                "install_date": char.install_date,
                            }
                            with open(json_path, "w", encoding="utf-8") as jf:
                                json.dump(metadata, jf, indent=4)
                        except Exception as save_err:
                            logger.warning(f"Failed to save enriched metadata for {char.name}: {save_err}")

                        enriched.append(char)
                except Exception as e:
                    logger.warning(f"Failed to enrich metadata for {char.name}: {e}")

            self.signals.result.emit(enriched)
            self.signals.finished.emit()
        except Exception as e:
            logger.error(f"EnrichMetadataWorker error: {e}")
            self.signals.error.emit(str(e))


class PrefetchSignals(QObject):
    page_ready = Signal(int, list) # page_num, characters

class PrefetchWorker(QRunnable):
    """
    Worker to proactively fetch next pages in the background.
    """
    def __init__(self, scraper: Scraper, start_page: int = 2, search_query: Optional[str] = None):
        super().__init__()
        self.scraper = scraper
        self.current_page = start_page
        self.search_query = search_query
        self.signals = PrefetchSignals()
        self.is_running = True
        
    @Slot()
    def run(self):
        while self.is_running:
            try:
                if not self.is_running: break
                
                chars, _ = self.scraper.get_character_list(self.current_page, search_query=self.search_query)
                if not chars:
                    break

                if not self.is_running: break

                self.signals.page_ready.emit(self.current_page, chars)
                self.current_page += 1
                
                # Sleep to be polite
                import time
                for _ in range(10): # Check stop every 10ms
                    if not self.is_running: break
                    time.sleep(0.01)
            except Exception as e:
                logger.error(f"Prefetch error: {e}")
                break
    
    def stop(self):
        self.is_running = False

class UpdateWorker(BaseWorker):
    """
    Worker to check for application updates.
    """
    def __init__(self, manager_factory: Callable[[], Any]):
        super().__init__()
        self.manager_factory = manager_factory # Avoid import loops by passing factory or class

    @Slot()
    def run(self):
        try:
            manager = self.manager_factory()
            exists, manifest = manager.check_for_updates()
            self.signals.result.emit((exists, manifest))
            self.signals.finished.emit()
        except Exception as e:
            logger.error(f"UpdateWorker error: {e}")
            self.signals.error.emit(str(e))

