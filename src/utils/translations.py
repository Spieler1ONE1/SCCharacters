import json
from pathlib import Path
from typing import Dict


LANGUAGES = {
    "es": "Español",
    "en": "English",
    "fr": "Français",
    "de": "Deutsch",
    "pt": "Português",
    "it": "Italiano",
    "ru": "Русский",
    "zh": "中文",
    "ja": "日本語",
    "ar": "العربية",
}


class Translator:
    """Loads translations lazily and falls back to English, then Spanish."""

    _instance = None
    _translations: Dict[str, Dict[str, str]]
    _locales_dir = Path(__file__).resolve().parent.parent / "locales"

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.current_lang = "es"
            cls._instance._translations = {}
        return cls._instance

    def _load_language(self, lang_code: str) -> Dict[str, str]:
        if lang_code not in LANGUAGES:
            return {}
        if lang_code not in self._translations:
            path = self._locales_dir / f"{lang_code}.json"
            try:
                with path.open("r", encoding="utf-8") as locale_file:
                    data = json.load(locale_file)
            except (OSError, json.JSONDecodeError):
                data = {}
            if not isinstance(data, dict):
                data = {}
            self._translations[lang_code] = data
        return self._translations[lang_code]

    def set_language(self, lang_code: str):
        if lang_code in LANGUAGES:
            self.current_lang = lang_code

    def get(self, key: str, **kwargs) -> str:
        text = self._load_language(self.current_lang).get(key)
        if text is None:
            text = self._load_language("en").get(key)
        if text is None:
            text = self._load_language("es").get(key, key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, IndexError, ValueError):
                return text
        return text


# Global instance
translator = Translator()
