import os
import shutil
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from src.core.chf_inspector import ChfInspector

logger = logging.getLogger(__name__)

# Known Star Citizen release channels / environments
KNOWN_ENVIRONMENTS = ["LIVE", "PTU", "EPTU", "TECH-PREVIEW", "EVO"]


@dataclass
class SyncReport:
    """Detailed report generated after synchronizing characters across environments."""
    source_env: str
    target_envs: List[str]
    copied_files: List[Tuple[str, str]] = field(default_factory=list)  # (filename, target_env)
    skipped_files: List[Tuple[str, str]] = field(default_factory=list)  # (filename, target_env)
    errors: List[str] = field(default_factory=list)

    @property
    def total_copied(self) -> int:
        return len(self.copied_files)

    @property
    def total_skipped(self) -> int:
        return len(self.skipped_files)


class EnvironmentSynchronizer:
    """
    Synchronizes valid .chf character presets across Star Citizen environments
    (LIVE, PTU, EPTU, TECH-PREVIEW, EVO) avoiding redundant writes via SHA-256 deduplication.
    """

    def __init__(
        self,
        sc_root_path: Optional[Union[str, Path]] = None,
        game_path: Optional[Union[str, Path]] = None,
        config_manager: Optional[object] = None,
    ):
        self.config_manager = config_manager
        self.sc_root = self._resolve_sc_root(sc_root_path, game_path)

    def _resolve_sc_root(
        self,
        sc_root_path: Optional[Union[str, Path]],
        game_path: Optional[Union[str, Path]],
    ) -> Optional[Path]:
        """Resolves the root StarCitizen directory containing LIVE, PTU, etc."""
        if sc_root_path:
            p = Path(sc_root_path).resolve()
            if p.exists():
                return p

        # Resolve from game_path or config_manager
        resolved_game_path = game_path
        if not resolved_game_path and self.config_manager and hasattr(self.config_manager, "get_game_path"):
            resolved_game_path = self.config_manager.get_game_path()

        if resolved_game_path:
            p = Path(resolved_game_path).resolve()
            # If path ends at CustomCharacters, walk upwards to find environment or StarCitizen root
            for parent in [p] + list(p.parents):
                if parent.name.lower() == "starcitizen":
                    return parent
                if parent.name in KNOWN_ENVIRONMENTS:
                    return parent.parent

        return None

    @staticmethod
    def _find_custom_characters_dir(env_dir: Path) -> Optional[Path]:
        """Finds or constructs the CustomCharacters path inside an environment directory."""
        if not env_dir.exists() or not env_dir.is_dir():
            return None

        # Check existing variations (case-insensitivity support for Linux/Wine/Windows)
        candidates = [
            env_dir / "user" / "client" / "0" / "CustomCharacters",
            env_dir / "USER" / "Client" / "0" / "CustomCharacters",
            env_dir / "user" / "Client" / "0" / "CustomCharacters",
            env_dir / "USER" / "client" / "0" / "CustomCharacters",
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate

        # Return default canonical casing
        return env_dir / "user" / "client" / "0" / "CustomCharacters"

    def detect_environments(self) -> Dict[str, Path]:
        """
        Detects all installed Star Citizen environments and returns their CustomCharacters directory path.
        Returns: {'LIVE': Path(...), 'PTU': Path(...), ...}
        """
        detected: Dict[str, Path] = {}
        if not self.sc_root or not self.sc_root.exists():
            return detected

        for env_name in KNOWN_ENVIRONMENTS:
            env_dir = self.sc_root / env_name
            if env_dir.exists() and env_dir.is_dir():
                char_dir = self._find_custom_characters_dir(env_dir)
                if char_dir:
                    detected[env_name] = char_dir

        # Also support custom PTU path configured in settings if present
        if self.config_manager and hasattr(self.config_manager, "get_custom_ptu_path"):
            custom_ptu = self.config_manager.get_custom_ptu_path()
            if custom_ptu:
                custom_path = Path(custom_ptu).resolve()
                if custom_path.exists() and custom_path.is_dir():
                    detected["Custom PTU"] = custom_path

        return detected

    def sync_environments(
        self,
        source_env: str = "LIVE",
        target_envs: Optional[List[str]] = None,
    ) -> SyncReport:
        """
        Synchronizes valid .chf files from source_env to target_envs.
        If target_envs is None, syncs to all other detected environments.
        Skips files if destination already contains a file with identical SHA-256.
        """
        available_envs = self.detect_environments()

        if source_env not in available_envs:
            report = SyncReport(source_env=source_env, target_envs=[])
            report.errors.append(f"Source environment '{source_env}' was not found.")
            return report

        source_dir = available_envs[source_env]
        if not source_dir.exists():
            report = SyncReport(source_env=source_env, target_envs=[])
            report.errors.append(f"Source characters directory does not exist: {source_dir}")
            return report

        # Determine target environments
        if target_envs is None:
            resolved_targets = [env for env in available_envs if env != source_env]
        else:
            resolved_targets = [env for env in target_envs if env in available_envs and env != source_env]

        report = SyncReport(source_env=source_env, target_envs=resolved_targets)

        if not resolved_targets:
            logger.info("No target environments found or specified for synchronization.")
            return report

        # Inspect source files
        source_files = list(source_dir.glob("*.chf"))
        valid_source_chfs: List[Tuple[Path, str]] = []  # (path, sha256)

        for src_file in source_files:
            meta = ChfInspector.inspect(src_file)
            if meta.is_valid:
                valid_source_chfs.append((src_file, meta.sha256))
            else:
                logger.warning(f"Skipping invalid source chf '{src_file.name}': {meta.validation_error}")

        # Synchronize to each target
        for target_name in resolved_targets:
            target_dir = available_envs[target_name]
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                err_msg = f"Failed to create target directory '{target_dir}': {e}"
                logger.error(err_msg)
                report.errors.append(err_msg)
                continue

            for src_file, src_sha256 in valid_source_chfs:
                dest_file = target_dir / src_file.name
                dest_json = target_dir / f"{src_file.stem}.json"
                src_json = source_dir / f"{src_file.stem}.json"

                # Check if dest file exists and has identical binary SHA-256
                if dest_file.exists():
                    dest_meta = ChfInspector.inspect(dest_file)
                    if dest_meta.is_valid and dest_meta.sha256 == src_sha256:
                        # Identical content: skip to preserve disk I/O and prevent unnecessary writes
                        report.skipped_files.append((src_file.name, target_name))
                        continue

                # Copy .chf
                try:
                    shutil.copy2(src_file, dest_file)
                    # If matching .json metadata exists, copy it too
                    if src_json.exists():
                        try:
                            shutil.copy2(src_json, dest_json)
                        except OSError as e_json:
                            logger.warning(f"Could not copy json metadata for {src_file.name}: {e_json}")

                    report.copied_files.append((src_file.name, target_name))
                    logger.info(f"Synchronized {src_file.name} -> {target_name}")
                except OSError as e:
                    err = f"Failed copying {src_file.name} to {target_name}: {e}"
                    logger.error(err)
                    report.errors.append(err)

        return report
