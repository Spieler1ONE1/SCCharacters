import logging
from PySide6.QtCore import QObject, Signal

logger = logging.getLogger(__name__)

class LoadoutController(QObject):
    """
    Controller responsible for managing collections and loadout deployment.
    Orchestrates equipping collections as active game presets via _storage.
    """
    loadout_deployment_started = Signal(str)              # collection_name
    loadout_deployed = Signal(str, int, int)              # collection_name, deployed_count, stored_count
    loadout_deployment_failed = Signal(str, str)          # collection_name, error_message
    bulk_add_finished = Signal(str, int)                  # collection_name, count

    def __init__(self, character_service, collection_manager, parent=None):
        super().__init__(parent)
        self._character_service = character_service
        self._collection_manager = collection_manager

    def deploy_loadout(self, collection_name: str):
        """Swaps active characters in CustomCharacters to only include those in collection_name."""
        self.loadout_deployment_started.emit(collection_name)
        try:
            deployed, stored = self._character_service.deploy_collection_as_loadout(
                collection_name, self._collection_manager
            )
            self.loadout_deployed.emit(collection_name, deployed, stored)
            logger.info(f"Deployed loadout '{collection_name}': {deployed} deployed, {stored} stored")
        except Exception as e:
            logger.error(f"Failed to deploy loadout '{collection_name}': {e}")
            self.loadout_deployment_failed.emit(collection_name, str(e))

    def bulk_add_to_collection(self, characters: list, collection_name: str):
        """Adds a list of characters to the specified collection."""
        try:
            count = 0
            for char in characters:
                self._collection_manager.add_to_collection(collection_name, char.name)
                count += 1
            self.bulk_add_finished.emit(collection_name, count)
            logger.info(f"Added {count} characters to collection '{collection_name}'")
        except Exception as e:
            logger.error(f"Failed to bulk add to collection '{collection_name}': {e}")
