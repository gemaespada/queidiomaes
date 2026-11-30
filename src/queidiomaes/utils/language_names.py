"""Dynamic ISO 639 / BCP-47 bilingual (Spanish & English) language name resolution."""

from __future__ import annotations

import gettext
import re
from functools import lru_cache

import pycountry

# Standard script/regional tag display overrides in English and Spanish
_REGIONAL_VARIANT_QUALIFIERS_EN: dict[str, str] = {
    "zh-cn": "Simplified",
    "zh-hans": "Simplified",
    "zh-sg": "Simplified",
    "zh-tw": "Traditional",
    "zh-hant": "Traditional",
    "zh-hk": "Traditional",
}

_REGIONAL_VARIANT_QUALIFIERS_ES: dict[str, str] = {
    "zh-cn": "Simplificado",
    "zh-hans": "Simplificado",
    "zh-sg": "Simplificado",
    "zh-tw": "Tradicional",
    "zh-hant": "Tradicional",
    "zh-hk": "Tradicional",
}

# Non-standard two-letter codes used by some translation packages (e.g., Argos Translate)
# mapped to their standard ISO 639-1 base + regional qualifier (EN, ES).
_ENGINE_SPECIFIC_CODE_MAP: dict[str, tuple[str, str | None, str | None]] = {
    "zt": ("zh", "Traditional", "Tradicional"),
    "pb": ("pt", "Brazil", "Brasil"),
    "iw": ("he", None, None),
    "in": ("id", None, None),
    "ji": ("yi", None, None),
}

# Equivalence groups bridging codes emitted by langdetect and codes used by Argos Translate.
_TRANSLATION_CODE_ALIASES: dict[str, tuple[str, ...]] = {
    "zh-cn": ("zh-cn", "zh"),
    "zh": ("zh", "zh-cn"),
    "zh-tw": ("zh-tw", "zt", "zh"),
    "zt": ("zt", "zh-tw", "zh"),
    "no": ("no", "nb", "nn"),
    "nb": ("nb", "no"),
    "pt": ("pt", "pb"),
    "pb": ("pb", "pt"),
}

# Normalization refinements for upstream pycountry Spanish gettext strings where the
# Debian iso-codes .mo catalog contains orthographic typos or untranslated ISO labels.
_SPANISH_ISO_REFINEMENTS: dict[str, str] = {
    "af": "Afrikáans",
    "ar": "Árabe",
    "az": "Azerbaiyano",
    "bn": "Bengalí",
    "el": "Griego",
    "gl": "Gallego",
    "gu": "Guyaratí",
    "ky": "Kirguís",
    "ml": "Malabar",
    "mr": "Maratí",
    "ms": "Malayo",
    "nb": "Noruego (Bokmål)",
    "ne": "Nepalí",
    "nl": "Neerlandés",
    "pa": "Panyabí",
    "sw": "Suajili",
    "te": "Telugú",
    "uk": "Ucraniano",
    "ur": "Urdú",
}

_ENGLISH_ISO_REFINEMENTS: dict[str, str] = {
    "bn": "Bengali",
    "el": "Greek",
    "ky": "Kyrgyz",
    "nb": "Norwegian (Bokmål)",
    "pa": "Panjabi",
}

_PARENTHETICAL_CLEANUP_RE = re.compile(r"\s*\((?:macrolanguage|[0-9]{4}-)\)\s*$", re.IGNORECASE)


@lru_cache(maxsize=1)
def _get_spanish_iso639_translator() -> gettext.NullTranslations:
    """Load pycountry's bundled Spanish gettext catalog for ISO 639-3."""
    try:
        return gettext.translation("iso639-3", pycountry.LOCALES_DIR, languages=["es"])
    except Exception:
        return gettext.NullTranslations()


@lru_cache(maxsize=1)
def _get_spanish_iso3166_translator() -> gettext.NullTranslations:
    """Load pycountry's bundled Spanish gettext catalog for ISO 3166-1 countries."""
    try:
        return gettext.translation("iso3166-1", pycountry.LOCALES_DIR, languages=["es"])
    except Exception:
        return gettext.NullTranslations()


def _clean_pycountry_name(raw_name: str) -> str:
    """Clean technical ISO 639 qualifiers (e.g. '(macrolanguage)', 'Modern Greek (1453-)')."""
    cleaned = _PARENTHETICAL_CLEANUP_RE.sub("", raw_name).strip()
    if cleaned.lower() == "modern greek":
        return "Greek"
    return cleaned


def _lookup_iso_language_record(base_code: str) -> object | None:
    """Look up a 2-letter or 3-letter language record in pycountry's ISO 639 database."""
    normalized = base_code.strip().lower()
    if not normalized:
        return None
    if len(normalized) == 2:
        return pycountry.languages.get(alpha_2=normalized)
    if len(normalized) == 3:
        return pycountry.languages.get(alpha_3=normalized)
    return None


def _lookup_iso_language_name_en(base_code: str) -> str | None:
    """Look up a 2-letter or 3-letter language code in English via pycountry."""
    normalized = base_code.strip().lower()
    if not normalized:
        return None
    if normalized in _ENGLISH_ISO_REFINEMENTS:
        return _ENGLISH_ISO_REFINEMENTS[normalized]

    lang = _lookup_iso_language_record(normalized)
    if lang is None:
        return None

    common_name = getattr(lang, "common_name", None)
    if isinstance(common_name, str) and common_name.strip():
        return common_name.strip()

    raw_name = getattr(lang, "name", None)
    if isinstance(raw_name, str) and raw_name.strip():
        return _clean_pycountry_name(raw_name)

    return None


def _lookup_iso_language_name_es(base_code: str) -> str | None:
    """Look up a 2-letter or 3-letter language code in Spanish via pycountry gettext."""
    normalized = base_code.strip().lower()
    if not normalized:
        return None
    if normalized in _SPANISH_ISO_REFINEMENTS:
        return _SPANISH_ISO_REFINEMENTS[normalized]

    lang = _lookup_iso_language_record(normalized)
    if lang is None:
        return None

    raw_name = getattr(lang, "name", None)
    if not isinstance(raw_name, str) or not raw_name.strip():
        return None

    translator = _get_spanish_iso639_translator()
    translated = translator.gettext(raw_name)
    cleaned = _clean_pycountry_name(translated)
    if cleaned:
        return cleaned[0].upper() + cleaned[1:]
    return None


def _lookup_region_name_en(region_code: str) -> str | None:
    """Look up an ISO 3166-1 alpha-2 or alpha-3 region code in English."""
    normalized = region_code.strip().upper()
    if not normalized:
        return None

    country = None
    if len(normalized) == 2:
        country = pycountry.countries.get(alpha_2=normalized)
    elif len(normalized) == 3:
        country = pycountry.countries.get(alpha_3=normalized)

    if country is None:
        return None

    common_name = getattr(country, "common_name", None)
    if isinstance(common_name, str) and common_name.strip():
        return common_name.strip()

    name = getattr(country, "name", None)
    if isinstance(name, str) and name.strip():
        return name.strip()

    return None


def _lookup_region_name_es(region_code: str) -> str | None:
    """Look up an ISO 3166-1 alpha-2 or alpha-3 region code in Spanish."""
    normalized = region_code.strip().upper()
    if not normalized:
        return None

    country = None
    if len(normalized) == 2:
        country = pycountry.countries.get(alpha_2=normalized)
    elif len(normalized) == 3:
        country = pycountry.countries.get(alpha_3=normalized)

    if country is None:
        return None

    raw_name = getattr(country, "common_name", None) or getattr(country, "name", None)
    if not isinstance(raw_name, str) or not raw_name.strip():
        return None

    translator = _get_spanish_iso3166_translator()
    return translator.gettext(raw_name).strip()


@lru_cache(maxsize=256)
def get_language_name_en(code: str, fallback_name: str | None = None) -> str:
    """Resolve a language code dynamically into a human-readable English name.

    Uses the ISO 639 standard database via `pycountry`. If the language code is unknown
    or custom, safely falls back to `fallback_name` or the language code itself.
    """
    if not isinstance(code, str) or not code.strip():
        return fallback_name.strip() if fallback_name and fallback_name.strip() else str(code)

    normalized = code.strip().lower()

    if normalized in _ENGINE_SPECIFIC_CODE_MAP:
        iso_base, qualifier_en, _ = _ENGINE_SPECIFIC_CODE_MAP[normalized]
        base_name = _lookup_iso_language_name_en(iso_base)
        if base_name:
            return f"{base_name} ({qualifier_en})" if qualifier_en else base_name

    if "-" in normalized:
        parts = normalized.split("-", maxsplit=1)
        base_part, subtag = parts[0], parts[1]
        base_name = _lookup_iso_language_name_en(base_part)
        if base_name:
            if normalized in _REGIONAL_VARIANT_QUALIFIERS_EN:
                qualifier = _REGIONAL_VARIANT_QUALIFIERS_EN[normalized]
                return f"{base_name} ({qualifier})"
            region_name = _lookup_region_name_en(subtag)
            if region_name:
                return f"{base_name} ({region_name})"
            return f"{base_name} ({subtag.upper()})"

    direct_name = _lookup_iso_language_name_en(normalized)
    if direct_name:
        return direct_name

    if fallback_name and fallback_name.strip():
        return fallback_name.strip()

    return normalized


@lru_cache(maxsize=256)
def get_language_name_es(code: str, fallback_name: str | None = None) -> str:
    """Resolve a language code dynamically into a human-readable Spanish name.

    Uses `pycountry` ISO 639-3 and ISO 3166-1 Spanish gettext locales with safe fallbacks.
    """
    if not isinstance(code, str) or not code.strip():
        return fallback_name.strip() if fallback_name and fallback_name.strip() else str(code)

    normalized = code.strip().lower()

    if normalized in _ENGINE_SPECIFIC_CODE_MAP:
        iso_base, _, qualifier_es = _ENGINE_SPECIFIC_CODE_MAP[normalized]
        base_name = _lookup_iso_language_name_es(iso_base)
        if base_name:
            return f"{base_name} ({qualifier_es})" if qualifier_es else base_name

    if "-" in normalized:
        parts = normalized.split("-", maxsplit=1)
        base_part, subtag = parts[0], parts[1]
        base_name = _lookup_iso_language_name_es(base_part)
        if base_name:
            if normalized in _REGIONAL_VARIANT_QUALIFIERS_ES:
                qualifier = _REGIONAL_VARIANT_QUALIFIERS_ES[normalized]
                return f"{base_name} ({qualifier})"
            region_name = _lookup_region_name_es(subtag)
            if region_name:
                return f"{base_name} ({region_name})"
            return f"{base_name} ({subtag.upper()})"

    direct_name = _lookup_iso_language_name_es(normalized)
    if direct_name:
        return direct_name

    if fallback_name and fallback_name.strip():
        return fallback_name.strip()

    return normalized


@lru_cache(maxsize=256)
def get_language_name(code: str, fallback_name: str | None = None) -> str:
    """Return the primary human-readable Spanish language name for `code`."""
    return get_language_name_es(code, fallback_name=fallback_name)


def is_valid_iso_or_engine_language_code(code: str) -> bool:
    """Return True if the code resolves to a known ISO 639 or engine language."""
    if not isinstance(code, str) or not code.strip():
        return False
    normalized = code.strip().lower()
    if normalized in _ENGINE_SPECIFIC_CODE_MAP:
        return True
    base_part = normalized.split("-", maxsplit=1)[0]
    return _lookup_iso_language_name_en(base_part) is not None


def get_translation_code_candidates(code: str) -> list[str]:
    """Return ordered candidate language codes to match against installed translation models."""
    normalized = code.strip().lower()
    if normalized in _TRANSLATION_CODE_ALIASES:
        return list(_TRANSLATION_CODE_ALIASES[normalized])
    if "-" in normalized:
        base = normalized.split("-", maxsplit=1)[0]
        return [normalized, base]
    return [normalized]
