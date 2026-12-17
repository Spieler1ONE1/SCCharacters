import os
import sys
import re
import logging
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse, parse_qs, unquote

from src.core.chf_inspector import ChfInspector

logger = logging.getLogger(__name__)

PROTOCOL_SCHEME = "biometrics"
REG_SUBKEY = r"Software\Classes\biometrics"


class UriProtocolHandler:
    """
    Handles registering and parsing 'biometrics://' custom URL schemes in Windows Registry
    under HKEY_CURRENT_USER (no administrator rights needed).
    """

    @classmethod
    def is_windows(cls) -> bool:
        return sys.platform.startswith("win")

    @classmethod
    def register_protocol(cls, executable_path: Optional[str] = None) -> bool:
        """
        Registers biometrics:// protocol in HKCU\\Software\\Classes\\biometrics.
        Points execution to the given executable or the currently running python / exe.
        """
        if not cls.is_windows():
            logger.info("Protocol registration is only supported on Windows.")
            return False

        try:
            import winreg

            if not executable_path:
                if getattr(sys, "frozen", False):
                    executable_path = sys.executable
                else:
                    # In development, launch python with main.py
                    main_py = Path(__file__).resolve().parent.parent / "main.py"
                    executable_path = f'"{sys.executable}" "{main_py}"'

            # Ensure proper quote wrapping
            if not executable_path.startswith('"') and " " in executable_path:
                cmd_value = f'"{executable_path}" "%1"'
            elif executable_path.startswith('"'):
                cmd_value = f'{executable_path} "%1"'
            else:
                cmd_value = f'"{executable_path}" "%1"'

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_SUBKEY) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:BioMetrics Protocol")
                winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{REG_SUBKEY}\shell\open\command") as cmd_key:
                winreg.SetValueEx(cmd_key, "", 0, winreg.REG_SZ, cmd_value)

            logger.info(f"Registered protocol {PROTOCOL_SCHEME}:// -> {cmd_value}")
            return True

        except Exception as e:
            logger.error(f"Failed to register {PROTOCOL_SCHEME}:// protocol in registry: {e}")
            return False

    @classmethod
    def unregister_protocol(cls) -> bool:
        """Unregisters biometrics:// from HKCU."""
        if not cls.is_windows():
            return False

        try:
            import winreg

            def delete_subkeys(root, path):
                try:
                    with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as key:
                        while True:
                            try:
                                subkey = winreg.EnumKey(key, 0)
                                delete_subkeys(root, f"{path}\\{subkey}")
                            except OSError:
                                break
                    winreg.DeleteKey(root, path)
                except OSError:
                    pass

            delete_subkeys(winreg.HKEY_CURRENT_USER, REG_SUBKEY)
            logger.info(f"Unregistered {PROTOCOL_SCHEME}:// protocol.")
            return True
        except Exception as e:
            logger.error(f"Failed to unregister {PROTOCOL_SCHEME}:// protocol: {e}")
            return False

    @classmethod
    def is_registered(cls) -> bool:
        """Checks if biometrics:// is currently registered in HKCU."""
        if not cls.is_windows():
            return False

        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{REG_SUBKEY}\shell\open\command") as key:
                val, _ = winreg.QueryValueEx(key, "")
                return bool(val)
        except OSError:
            return False

    @classmethod
    def sanitize_filename(cls, raw_name: str) -> str:
        """
        Sanitizes character filename against Path Traversal and illegal characters.
        Prevents '../', slashes, and reserved Windows characters.
        Ensures a clean filename ending with .chf.
        """
        if not raw_name:
            return "unnamed_character.chf"

        # Remove path separators and parent directory tokens
        clean = raw_name.replace("/", " ").replace("\\", " ").replace("..", "")
        # Remove characters forbidden in Windows filenames: <>:"/\|?*
        clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", clean)
        # Collapse whitespace
        clean = re.sub(r"\s+", " ", clean).strip(". ")

        if not clean:
            clean = "preset_character"

        # Ensure .chf suffix
        if not clean.lower().endswith(".chf"):
            clean = f"{clean}.chf"

        return clean

    @classmethod
    def parse_uri(cls, uri_str: str) -> Optional[Dict[str, str]]:
        """
        Parses a biometrics URI:
        Format: biometrics://install?url=<encoded_url>&name=<char_name>&env=<LIVE|PTU>
        Returns:
            {
                'action': 'install',
                'url': 'https://...',
                'name': 'Sanitized Name',
                'filename': 'Sanitized_Name.chf',
                'env': 'LIVE'
            }
        Returns None if parsing fails or invalid action.
        """
        if not uri_str:
            return None

        clean_uri = uri_str.strip().strip('"').strip("'")
        if not clean_uri.lower().startswith(f"{PROTOCOL_SCHEME}:"):
            return None

        try:
            parsed = urlparse(clean_uri)
            action = parsed.netloc if parsed.netloc else parsed.path.lstrip("/")

            # In some URI representations "biometrics://install?..." -> netloc='install', path=''
            # In "biometrics:install?..." -> netloc='', path='install'
            if "?" in action:
                action = action.split("?", 1)[0]

            query_dict = parse_qs(parsed.query)

            raw_url_list = query_dict.get("url", [])
            if not raw_url_list:
                return None

            download_url = unquote(raw_url_list[0].strip())
            # Basic validation of URL schema
            if not download_url.lower().startswith(("http://", "https://")):
                logger.warning(f"Invalid URL protocol in biometrics URI: {download_url}")
                return None

            raw_name = query_dict.get("name", [""])[0]
            if not raw_name:
                # Derive name from URL basename if missing
                url_name = unquote(Path(urlparse(download_url).path).stem)
                raw_name = url_name or "Custom_Character"

            sanitized_filename = cls.sanitize_filename(raw_name)
            character_display_name = Path(sanitized_filename).stem.replace("_", " ").title()

            env_target = query_dict.get("env", ["LIVE"])[0].strip().upper()
            if env_target not in ["LIVE", "PTU", "EPTU", "TECH-PREVIEW", "EVO"]:
                env_target = "LIVE"

            return {
                "action": action.lower() or "install",
                "url": download_url,
                "name": character_display_name,
                "filename": sanitized_filename,
                "env": env_target,
            }

        except Exception as e:
            logger.error(f"Failed parsing biometrics URI '{uri_str}': {e}")
            return None

    @classmethod
    def execute_uri(cls, uri_str: str, config_manager) -> Tuple[bool, str]:
        """
        Parses and performs the installation action requested by a biometrics:// URI.
        Returns: (success: bool, message: str)
        """
        data = cls.parse_uri(uri_str)
        if not data:
            return False, "Invalid or malformed biometrics:// URI."

        if data["action"] != "install":
            return False, f"Unsupported action: {data['action']}"

        import requests
        from src.core.env_sync import EnvironmentSynchronizer

        # Determine target directory
        sync = EnvironmentSynchronizer(config_manager=config_manager)
        envs = sync.detect_environments()
        target_env = data["env"]

        if target_env in envs:
            dest_dir = envs[target_env]
        else:
            dest_dir = Path(config_manager.get_game_path())

        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / data["filename"]

        # Download preset
        try:
            resp = requests.get(data["url"], timeout=15)
            resp.raise_for_status()
            content = resp.content

            # Validate binary integrity before saving
            tmp_test_file = dest_dir / f"{data['filename']}.tmp"
            with open(tmp_test_file, "wb") as f:
                f.write(content)

            meta = ChfInspector.inspect(tmp_test_file)
            if not meta.is_valid:
                tmp_test_file.unlink(missing_ok=True)
                return False, f"Invalid character file from URL: {meta.validation_error}"

            # Replace with validated file
            os.replace(tmp_test_file, dest_file)

            # Generate matching .json metadata
            json_path = dest_file.with_suffix(".json")
            import json
            import time
            meta_json = {
                "id": dest_file.stem,
                "name": data["name"],
                "description": f"Installed via biometrics:// protocol from {urlparse(data['url']).netloc}",
                "author": "Online Preset",
                "download_url": data["url"],
                "image_url": "",
                "installed_at": time.time(),
                "tags": [data["env"], "Protocol Install"]
            }
            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump(meta_json, jf, indent=4)

            logger.info(f"Successfully installed character via protocol: {dest_file}")
            return True, f"Character '{data['name']}' installed into {target_env}."

        except Exception as e:
            logger.error(f"Error executing URI install: {e}")
            return False, f"Download/installation failed: {e}"
