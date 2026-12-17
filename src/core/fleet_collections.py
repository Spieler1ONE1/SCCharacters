import os
import json
import time
import logging
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional, Union

logger = logging.getLogger(__name__)

# Standard Star Citizen archetype tags
DEFAULT_TAG_SUGGESTIONS = [
    "UEE",
    "Pirata",
    "Médico",
    "Industrial",
    "Casual",
    "Militar",
    "Bounty Hunter",
    "Cazarrecompensas",
]


@dataclass
class CharacterProfileEntry:
    """
    Persistent profile entry indexed by binary SHA-256 hash.
    Preserves user favorites, tags, notes, and metadata independently of filename or environment.
    """
    sha256: str
    favorite: bool = False
    tags: List[str] = field(default_factory=list)
    notes: str = ""
    character_name: str = ""
    last_seen_path: str = ""
    updated_at: float = field(default_factory=lambda: time.time())

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "CharacterProfileEntry":
        return cls(
            sha256=data.get("sha256", ""),
            favorite=bool(data.get("favorite", False)),
            tags=list(data.get("tags", [])),
            notes=str(data.get("notes", "")),
            character_name=str(data.get("character_name", "")),
            last_seen_path=str(data.get("last_seen_path", "")),
            updated_at=float(data.get("updated_at", 0.0)),
        )


class FleetCollectionsManager:
    """
    Persistent manager for character profiles, favorites, notes, and tags indexed by SHA-256.
    Uses atomic writes with .tmp files to prevent corruption.
    """

    def __init__(self, storage_path: Optional[Union[str, Path]] = None):
        if storage_path:
            self.file_path = Path(storage_path).resolve()
        else:
            # Fallback to local appdata or user config
            from PySide6.QtCore import QStandardPaths
            config_dir = Path(QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation))
            config_dir.mkdir(parents=True, exist_ok=True)
            self.file_path = config_dir / "fleet_profiles.json"

        self.profiles: Dict[str, CharacterProfileEntry] = {}
        self.load()

    def load(self) -> None:
        """Loads profiles from JSON file."""
        if not self.file_path.exists():
            self.profiles = {}
            return

        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, dict):
                self.profiles = {
                    sha: CharacterProfileEntry.from_dict(val)
                    for sha, val in data.items()
                    if isinstance(val, dict)
                }
            else:
                self.profiles = {}
        except Exception as e:
            logger.error(f"Failed to load fleet profiles from {self.file_path}: {e}")
            self.profiles = {}

    def save(self) -> bool:
        """
        Atomics save using a temporary file in the same directory,
        then replacing the target to prevent partial writes.
        """
        try:
            target_dir = self.file_path.parent
            target_dir.mkdir(parents=True, exist_ok=True)

            tmp_path = target_dir / f"{self.file_path.name}.tmp"
            serialized = {sha: entry.to_dict() for sha, entry in self.profiles.items()}

            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(serialized, f, indent=2, ensure_ascii=False)

            # Atomic replace
            os.replace(tmp_path, self.file_path)
            return True
        except Exception as e:
            logger.error(f"Failed atomic save of fleet profiles to {self.file_path}: {e}")
            return False

    def get_profile(self, sha256: str) -> Optional[CharacterProfileEntry]:
        """Gets a profile by SHA-256 hash or returns None."""
        if not sha256:
            return None
        return self.profiles.get(sha256)

    def get_or_create_profile(
        self,
        sha256: str,
        name: str = "",
        path: str = "",
    ) -> CharacterProfileEntry:
        """Returns existing profile or initializes a new entry for the given SHA-256."""
        if not sha256:
            raise ValueError("SHA-256 cannot be empty.")

        if sha256 not in self.profiles:
            self.profiles[sha256] = CharacterProfileEntry(
                sha256=sha256,
                character_name=name,
                last_seen_path=path,
                updated_at=time.time(),
            )
            self.save()
        else:
            profile = self.profiles[sha256]
            changed = False
            if name and not profile.character_name:
                profile.character_name = name
                changed = True
            if path and profile.last_seen_path != path:
                profile.last_seen_path = path
                changed = True
            if changed:
                profile.updated_at = time.time()
                self.save()

        return self.profiles[sha256]

    def set_favorite(self, sha256: str, is_fav: bool, name: str = "", path: str = "") -> None:
        """Sets favorite status for a profile."""
        profile = self.get_or_create_profile(sha256, name=name, path=path)
        profile.favorite = is_fav
        profile.updated_at = time.time()
        self.save()

    def is_favorite(self, sha256: str) -> bool:
        """Checks if a character SHA-256 is marked as favorite."""
        profile = self.get_profile(sha256)
        return bool(profile and profile.favorite)

    def add_tag(self, sha256: str, tag: str, name: str = "", path: str = "") -> None:
        """Adds a tag to the profile if not already present."""
        clean_tag = tag.strip()
        if not clean_tag:
            return
        profile = self.get_or_create_profile(sha256, name=name, path=path)
        if clean_tag not in profile.tags:
            profile.tags.append(clean_tag)
            profile.updated_at = time.time()
            self.save()

    def remove_tag(self, sha256: str, tag: str) -> None:
        """Removes a tag from the profile."""
        clean_tag = tag.strip()
        profile = self.get_profile(sha256)
        if profile and clean_tag in profile.tags:
            profile.tags.remove(clean_tag)
            profile.updated_at = time.time()
            self.save()

    def set_tags(self, sha256: str, tags: List[str], name: str = "", path: str = "") -> None:
        """Replaces the tag list for the profile."""
        clean_tags = [t.strip() for t in tags if t.strip()]
        # Remove duplicates preserving order
        unique_tags = list(dict.fromkeys(clean_tags))
        profile = self.get_or_create_profile(sha256, name=name, path=path)
        profile.tags = unique_tags
        profile.updated_at = time.time()
        self.save()

    def get_tags(self, sha256: str) -> List[str]:
        """Returns the list of tags for a character SHA-256."""
        profile = self.get_profile(sha256)
        return list(profile.tags) if profile else []

    def set_notes(self, sha256: str, notes: str, name: str = "", path: str = "") -> None:
        """Sets user notes for a character."""
        profile = self.get_or_create_profile(sha256, name=name, path=path)
        profile.notes = notes.strip()
        profile.updated_at = time.time()
        self.save()

    def get_notes(self, sha256: str) -> str:
        """Gets user notes for a character."""
        profile = self.get_profile(sha256)
        return profile.notes if profile else ""

    def get_all_tags(self) -> List[str]:
        """Returns a sorted list of all unique tags currently in use across all profiles."""
        tags_set = set(DEFAULT_TAG_SUGGESTIONS)
        for profile in self.profiles.values():
            tags_set.update(profile.tags)
        return sorted(tags_set)

    def filter_profiles(
        self,
        profiles: List[CharacterProfileEntry],
        only_favorites: bool = False,
        required_tag: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> List[CharacterProfileEntry]:
        """
        Filters and sorts a list of profiles:
        - only_favorites: if True, only favorites are kept
        - required_tag: if specified and not empty, only profiles with this tag are kept
        - search_query: searches character name, notes, and tags (case-insensitive)
        - Sorting: Always orders favorites first, then by name ascending.
        """
        filtered: List[CharacterProfileEntry] = []
        clean_query = search_query.lower().strip() if search_query else ""
        clean_tag = required_tag.lower().strip() if required_tag else ""

        for p in profiles:
            if only_favorites and not p.favorite:
                continue

            if clean_tag and not any(t.lower() == clean_tag for t in p.tags):
                continue

            if clean_query:
                name_match = clean_query in p.character_name.lower()
                notes_match = clean_query in p.notes.lower()
                tags_match = any(clean_query in t.lower() for t in p.tags)
                if not (name_match or notes_match or tags_match):
                    continue

            filtered.append(p)

        # Sort favorites first, then alphabetical by character name
        filtered.sort(key=lambda p: (not p.favorite, (p.character_name or "").lower()))
        return filtered
