"""Interface texts in two languages (ТЗ 3.1.2, ТП 4.6)."""
import json
from pathlib import Path

from backend.config import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES

LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"


class I18n:
    def __init__(self, locales_dir: Path = LOCALES_DIR):
        self.texts: dict[str, dict[str, str]] = {}
        for lang in SUPPORTED_LANGUAGES:
            with open(locales_dir / f"{lang}.json", encoding="utf-8") as f:
                self.texts[lang] = json.load(f)

    def t(self, key: str, lang: str, **kwargs) -> str:
        text = self.texts.get(lang, {}).get(key) or self.texts[DEFAULT_LANGUAGE].get(key) or key
        return text.format(**kwargs) if kwargs else text


def language_from_telegram(language_code: str | None) -> str:
    """First contact: English for 'en', Ukrainian otherwise (ТП 4.6)."""
    return "en" if (language_code or "").lower().startswith("en") else "uk"
