import pytest
import os
import sys
import shutil
from unittest.mock import MagicMock

# QtWebEngine crashes on teardown under the "offscreen" platform plugin on
# Windows, so only force offscreen where there is no display (headless CI).
if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from src.core.config_manager import ConfigManager

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        # Required by QtWebEngine (CreateTab) and must precede QApplication.
        QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
        app = QApplication(sys.argv or [""])
    return app

try:
    import pytestqt
except ImportError:
    @pytest.fixture
    def qtbot(qapp):
        class QtBotMock:
            def addWidget(self, widget):
                pass

            class SignalBlocker:
                def __init__(self, signal):
                    self.signal = signal
                    self.args = None

                def __enter__(self):
                    self.signal.connect(self._callback)
                    return self

                def __exit__(self, exc_type, exc_val, exc_tb):
                    try:
                        self.signal.disconnect(self._callback)
                    except Exception:
                        pass

                def _callback(self, *args):
                    self.args = list(args)

            def waitSignal(self, signal, timeout=1000):
                return self.SignalBlocker(signal)

        return QtBotMock()

@pytest.fixture
def temp_game_dir(tmp_path):
    """Creates a temporary game directory for testing."""
    game_dir = tmp_path / "StarCitizen" / "LIVE" / "user" / "client" / "0" / "CustomCharacters"
    game_dir.mkdir(parents=True, exist_ok=True)
    return str(game_dir)

@pytest.fixture
def mock_config_manager(temp_game_dir):
    """Mocks ConfigManager to return the temporary game directory."""
    mock = MagicMock(spec=ConfigManager)
    mock.get_game_path.return_value = temp_game_dir
    return mock
