import os
import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Union

logger = logging.getLogger(__name__)

# Standard Star Citizen CHF binary sizes:
# Standard size is 4096 B (4 KB), but valid custom characters range between 256 B and 64 KB.
MIN_CHF_SIZE_BYTES = 256
MAX_CHF_SIZE_BYTES = 64 * 1024  # 64 KB

# Signatures of erroneous text/HTML/JSON downloads instead of true binary character presets
INVALID_PREFIX_PATTERNS = (
    b"<!doctype",
    b"<html",
    b"<?xml",
    b"{",
    b"[",
)


@dataclass
class ChfMetadata:
    """Metadata and binary validation results for a Star Citizen .chf file."""
    path: Path
    filename: str
    file_size: int
    sha256: str
    header_hex: str
    modified_time: float
    is_valid: bool
    validation_error: Optional[str] = None


class ChfInspector:
    """
    Binary integrity inspector and duplicate detector for Star Citizen .chf character files.
    """

    @classmethod
    def inspect(cls, file_path: Union[str, Path]) -> ChfMetadata:
        """
        Inspects and validates the binary integrity of a .chf character file.
        Returns a ChfMetadata object with validation status, SHA-256, and header hex.
        """
        path = Path(file_path).resolve()

        if not path.exists():
            return ChfMetadata(
                path=path,
                filename=path.name,
                file_size=0,
                sha256="",
                header_hex="",
                modified_time=0.0,
                is_valid=False,
                validation_error=f"File not found: {path}",
            )

        if not path.is_file():
            return ChfMetadata(
                path=path,
                filename=path.name,
                file_size=0,
                sha256="",
                header_hex="",
                modified_time=0.0,
                is_valid=False,
                validation_error=f"Target is not a regular file: {path}",
            )

        # Check extension
        if path.suffix.lower() != ".chf":
            return ChfMetadata(
                path=path,
                filename=path.name,
                file_size=0,
                sha256="",
                header_hex="",
                modified_time=path.stat().st_mtime if path.exists() else 0.0,
                is_valid=False,
                validation_error=f"Invalid extension '{path.suffix}'. Expected '.chf'.",
            )

        try:
            stat_info = path.stat()
            file_size = stat_info.st_size
            mtime = stat_info.st_mtime

            # Check size bounds
            if file_size < MIN_CHF_SIZE_BYTES:
                return ChfMetadata(
                    path=path,
                    filename=path.name,
                    file_size=file_size,
                    sha256="",
                    header_hex="",
                    modified_time=mtime,
                    is_valid=False,
                    validation_error=f"File too small ({file_size} B). Minimum valid size is {MIN_CHF_SIZE_BYTES} B.",
                )

            if file_size > MAX_CHF_SIZE_BYTES:
                return ChfMetadata(
                    path=path,
                    filename=path.name,
                    file_size=file_size,
                    sha256="",
                    header_hex="",
                    modified_time=mtime,
                    is_valid=False,
                    validation_error=f"File too large ({file_size} B). Maximum valid size is {MAX_CHF_SIZE_BYTES} B.",
                )

            with open(path, "rb") as f:
                content = f.read()

            # Verify actual read size
            actual_size = len(content)
            if actual_size < MIN_CHF_SIZE_BYTES:
                return ChfMetadata(
                    path=path,
                    filename=path.name,
                    file_size=actual_size,
                    sha256="",
                    header_hex="",
                    modified_time=mtime,
                    is_valid=False,
                    validation_error=f"Read fewer bytes than expected ({actual_size} B).",
                )

            # Check if file is completely filled with null bytes
            if content == b"\x00" * actual_size:
                return ChfMetadata(
                    path=path,
                    filename=path.name,
                    file_size=actual_size,
                    sha256=hashlib.sha256(content).hexdigest(),
                    header_hex=content[:16].hex(),
                    modified_time=mtime,
                    is_valid=False,
                    validation_error="File is corrupt: contains only null (0x00) bytes.",
                )

            # Check for accidental web/html/json error downloads
            stripped_start = content[:64].lstrip().lower()
            for pattern in INVALID_PREFIX_PATTERNS:
                if stripped_start.startswith(pattern):
                    return ChfMetadata(
                        path=path,
                        filename=path.name,
                        file_size=actual_size,
                        sha256=hashlib.sha256(content).hexdigest(),
                        header_hex=content[:16].hex(),
                        modified_time=mtime,
                        is_valid=False,
                        validation_error=f"File is text/HTML/JSON payload ('{pattern.decode('latin-1')}'), not binary .chf data.",
                    )

            # Valid binary .chf file
            sha256_hash = hashlib.sha256(content).hexdigest()
            header_hex = content[:16].hex()

            return ChfMetadata(
                path=path,
                filename=path.name,
                file_size=actual_size,
                sha256=sha256_hash,
                header_hex=header_hex,
                modified_time=mtime,
                is_valid=True,
                validation_error=None,
            )

        except OSError as e:
            logger.error(f"I/O error inspecting {path}: {e}")
            return ChfMetadata(
                path=path,
                filename=path.name,
                file_size=0,
                sha256="",
                header_hex="",
                modified_time=0.0,
                is_valid=False,
                validation_error=f"I/O Error reading file: {e}",
            )

    @classmethod
    def is_valid_chf(cls, file_path: Union[str, Path]) -> bool:
        """Convenience method returning True if file passes binary inspection."""
        return cls.inspect(file_path).is_valid

    @classmethod
    def find_duplicates(cls, directory: Union[str, Path], recursive: bool = False) -> Dict[str, List[Path]]:
        """
        Scans directory for .chf files and returns a dictionary of duplicates grouped by SHA-256.
        Format: {sha256_hash: [Path('char1.chf'), Path('char2.chf')]}
        Only includes entries with 2 or more files with identical binary content.
        """
        dir_path = Path(directory)
        if not dir_path.exists() or not dir_path.is_dir():
            return {}

        pattern = "**/*.chf" if recursive else "*.chf"
        files_by_hash: Dict[str, List[Path]] = {}

        try:
            for file_path in dir_path.glob(pattern):
                if file_path.is_file():
                    meta = cls.inspect(file_path)
                    if meta.is_valid and meta.sha256:
                        files_by_hash.setdefault(meta.sha256, []).append(file_path)
        except Exception as e:
            logger.error(f"Error scanning duplicates in {directory}: {e}")

        # Return only hashes with duplicate files
        return {sha: paths for sha, paths in files_by_hash.items() if len(paths) > 1}
