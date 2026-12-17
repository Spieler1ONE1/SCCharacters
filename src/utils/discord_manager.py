import logging
import time
from pypresence import Presence
import asyncio
from PySide6.QtCore import QThread, Signal, QObject, Slot

logger = logging.getLogger(__name__)

DEFAULT_APP_ICON = "https://raw.githubusercontent.com/Spieler1ONE1/SCCharacters/main/src/assets/icons/app_icon.png"

class DiscordWorker(QObject):
    """Worker to handle Discord RPC in a separate thread to avoid freezing UI."""
    finished = Signal()
    
    def __init__(self, client_id):
        super().__init__()
        self.client_id = client_id
        self.rpc = None
        self.connected = False
        self.disabled = False
        self._start_time = None

    @Slot()
    def connect(self):
        if self.disabled:
             return

        try:
            self.rpc = Presence(self.client_id)
            self.rpc.connect()
            self.connected = True
            self._start_time = time.time()
            logger.info("Discord RPC Connected")
        except Exception as e:
            err_str = str(e)
            if "4000" in err_str or "Client ID is Invalid" in err_str:
                 logger.warning(f"Discord RPC Disabled: Invalid Client ID ({err_str}).")
                 self.disabled = True
            else:
                 logger.warning(f"Discord RPC failed to connect: {e}")
            self.connected = False

    @Slot(str, str, str, str)
    def update_status(self, details, state, large_image, large_text):
        if self.disabled:
            return

        if not self.connected:
            # Try to reconnect once if not connected
            self.connect()
            if not self.connected:
                return
        
        img = large_image or DEFAULT_APP_ICON
        txt = large_text or "BioMetrics - SC Character Manager"

        try:
            self.rpc.update(
                name="BioMetrics",
                details=details,
                state=state,
                large_image=img,
                large_text=txt,
                small_image=DEFAULT_APP_ICON,
                small_text="BioMetrics",
                buttons=[
                    {"label": "Web Oficial", "url": "https://www.star-citizen-characters.com"},
                    {"label": "Editor StarChar", "url": "https://starchar.app"}
                ],
                start=self._start_time
            )
        except Exception:
            try:
                # Fallback without buttons/extra fields if Discord rejects buttons for the app
                self.rpc.update(
                    details=details,
                    state=state,
                    large_image=img,
                    large_text=txt,
                    start=self._start_time
                )
            except Exception as e2:
                logger.warning(f"Failed to update Discord status: {e2}")
                self.connected = False

    @Slot()
    def clear(self):
        if self.connected:
            try:
                self.rpc.clear()
            except Exception as e:
                logger.debug(f"Discord RPC clear failed: {e}")

    @Slot()
    def close(self):
        if self.connected:
            try:
                self.rpc.close()
            except Exception as e:
                logger.debug(f"Discord RPC close failed: {e}")
        self.finished.emit()

class DiscordManager(QObject):
    # Signals to communicate with worker
    _request_connect = Signal()
    _request_update = Signal(str, str, str, str)
    _request_close = Signal()

    CLIENT_ID = "1322368759676665856"
    
    def __init__(self, config_manager=None):
        super().__init__()
        
        # Determine client ID (configurable via config.json)
        client_id = self.CLIENT_ID
        if config_manager and hasattr(config_manager, 'config'):
            client_id = str(config_manager.config.get("discord_client_id") or self.CLIENT_ID)

        # Setup Thread
        self.thread = QThread()
        self.worker = DiscordWorker(client_id)
        self.worker.moveToThread(self.thread)
        
        # Connect Signals
        self.thread.started.connect(self.worker.connect)
        self._request_connect.connect(self.worker.connect)
        self._request_update.connect(self.worker.update_status)
        self._request_close.connect(self.worker.close)
        
        # Cleanup
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        
        self.thread.start()

    def update_presence(self, details="Explorando Personajes", state="BioMetrics Online", large_image=None, large_text=None):
        self._request_update.emit(
            details, 
            state,
            large_image or DEFAULT_APP_ICON,
            large_text or "BioMetrics - SC Character Manager"
        )
            
    def close(self):
        self._request_close.emit()
        self.thread.quit()
        self.thread.wait()
