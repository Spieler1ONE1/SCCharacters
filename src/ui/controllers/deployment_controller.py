import os
import logging
from pathlib import Path
from PySide6.QtCore import QObject, Signal

logger = logging.getLogger(__name__)

class DeploymentController(QObject):
    """
    Controller responsible for deploying characters between environments (PTU, EPTU, etc.)
    and launching Star Citizen or the RSI Launcher.
    """
    deployment_started = Signal(str)                         # message
    deployment_finished = Signal(bool, str, int, list)       # success, message, count, target_names
    game_launch_started = Signal(str)                        # message/executable name
    game_launch_failed = Signal(str)                         # error message

    def __init__(self, character_service, config_manager, parent=None):
        super().__init__(parent)
        self._character_service = character_service
        self._config_manager = config_manager

    def deploy_to_ptu(self):
        """Deploys characters from LIVE to other detected environments (PTU, EPTU, Tech Preview)."""
        self.deployment_started.emit("Deploying characters to other environments...")
        try:
            count, num_envs, target_names = self._character_service.deploy_to_ptu()
            if num_envs == 0:
                self.deployment_finished.emit(False, "No alternative Star Citizen environments (PTU/EPTU) found.", 0, [])
            else:
                env_str = ", ".join(target_names)
                msg = f"Deployed {count} characters to {num_envs} environment(s): {env_str}"
                self.deployment_finished.emit(True, msg, count, target_names)
        except Exception as e:
            logger.error(f"PTU deployment failed: {e}")
            self.deployment_finished.emit(False, f"Deployment error: {str(e)}", 0, [])

    def launch_game(self):
        """Attempts to find and launch the RSI Launcher or Star Citizen executable."""
        try:
            game_path = self._config_manager.get_game_path()
            if not game_path:
                self.game_launch_failed.emit("Game path is not configured.")
                return

            path_obj = Path(game_path)

            # Strategy 1: Find RSI Launcher (sibling to StarCitizen folder)
            root_sc_dir = None
            for parent in [path_obj] + list(path_obj.parents):
                if parent.name.lower() == "starcitizen":
                    root_sc_dir = parent
                    break
                if parent.name in ["LIVE", "PTU", "EPTU", "TECH-PREVIEW"]:
                    root_sc_dir = parent.parent
                    break

            launcher_path = None
            if root_sc_dir:
                install_root = root_sc_dir.parent
                candidates = [
                    install_root / "RSI Launcher" / "RSI Launcher.exe",
                    install_root / "RSI Launcher" / "launcher" / "RSI Launcher.exe",
                    Path("C:/Program Files/Roberts Space Industries/RSI Launcher/RSI Launcher.exe"),
                ]
                for cand in candidates:
                    if cand.exists():
                        launcher_path = cand
                        break

            # Strategy 2: Find Game Exe directly
            game_exe_path = None
            env_dir = None
            for parent in [path_obj] + list(path_obj.parents):
                if parent.name in ["LIVE", "PTU", "EPTU", "TECH-PREVIEW"]:
                    env_dir = parent
                    break

            if env_dir:
                game_exe_path = env_dir / "Bin64" / "StarCitizen.exe"

            # Execute
            if launcher_path and launcher_path.exists():
                self.game_launch_started.emit(f"Starting {launcher_path.name}...")
                os.startfile(launcher_path)
                return

            if game_exe_path and game_exe_path.exists():
                self.game_launch_started.emit("Starting StarCitizen.exe directly...")
                os.startfile(game_exe_path)
                return

            # Failed to find either
            msg = "Could not automatically find 'RSI Launcher.exe' or 'StarCitizen.exe'."
            if root_sc_dir:
                msg += f"\nDetected Game Root: {root_sc_dir}"
            else:
                msg += "\nCould not detect 'StarCitizen' folder in path tree."
            self.game_launch_failed.emit(msg)

        except Exception as e:
            logger.error(f"Failed to launch game: {e}")
            self.game_launch_failed.emit(f"Launch error: {str(e)}")
