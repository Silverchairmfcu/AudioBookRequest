"""Small translation layer for the web UI.

Messages are keyed by their English source text, so templates stay readable
and any string without a translation falls back to English. The active locale
is tracked in a context variable and resolved from the user's language setting
(the same value that filters the catalog) or, when unset, from the browser's
Accept-Language header.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from pathlib import Path
from typing import cast

DEFAULT_LOCALE = "en"
SUPPORTED_LOCALES: dict[str, str] = {"en": "English", "de": "Deutsch"}

# Audible language names (see app/internal/audible/languages.py) mapped to a
# UI locale. Add a locale file and an entry here to support another language.
LANGUAGE_TO_LOCALE: dict[str, str] = {
    "english": "en",
    "german": "de",
}

LOCALES_DIR = Path(__file__).resolve().parent / "locales"
_current_locale: ContextVar[str] = ContextVar("abr_locale", default=DEFAULT_LOCALE)


@cache
def _catalog(locale: str) -> dict[str, str]:
    path = LOCALES_DIR / f"{locale}.json"
    if not path.is_file():
        return {}
    raw = cast("object", json.loads(path.read_text(encoding="utf-8")))
    if not isinstance(raw, dict):
        return {}
    return {
        key: value
        for key, value in cast("dict[object, object]", raw).items()
        if isinstance(key, str) and isinstance(value, str)
    }


def normalize_locale(locale: str | None) -> str:
    if not locale:
        return DEFAULT_LOCALE
    base = locale.strip().lower().replace("_", "-").split("-")[0]
    return base if base in SUPPORTED_LOCALES else DEFAULT_LOCALE


def get_locale() -> str:
    return _current_locale.get()


@contextmanager
def use_locale(locale: str | None) -> Iterator[None]:
    if not locale:
        yield
        return
    token = _current_locale.set(normalize_locale(locale))
    try:
        yield
    finally:
        _current_locale.reset(token)


def locale_for_language(language: str | None) -> str | None:
    """Return the UI locale for an Audible language name, if supported."""
    if not language:
        return None
    return LANGUAGE_TO_LOCALE.get(language.strip().lower())


def user_locale(user: object | None) -> str | None:
    """Pick the UI locale from a user's language setting.

    Returns None when the user has no language set so callers can fall back to
    the browser language. A language without UI translation (e.g. french)
    resolves to English instead of falling through to the browser locale.
    """
    language = getattr(user, "language", None)
    if not isinstance(language, str) or not language.strip():
        return None
    return locale_for_language(language) or DEFAULT_LOCALE


def locale_from_accept_language(header: str | None) -> str:
    if not header:
        return DEFAULT_LOCALE
    candidates: list[tuple[float, str]] = []
    for part in header.split(","):
        bits = part.strip().split(";")
        code = bits[0].strip().lower()
        if not code:
            continue
        quality = 1.0
        for param in bits[1:]:
            param = param.strip()
            if param.startswith("q="):
                try:
                    quality = float(param[2:])
                except ValueError:
                    quality = 0.0
        candidates.append((quality, code))
    for _, code in sorted(candidates, key=lambda item: item[0], reverse=True):
        base = code.replace("_", "-").split("-")[0]
        if base in SUPPORTED_LOCALES:
            return base
    return DEFAULT_LOCALE


def resolve_locale(
    language: str | None = None, accept_language: str | None = None
) -> str:
    if language and language.strip():
        return locale_for_language(language) or DEFAULT_LOCALE
    return locale_from_accept_language(accept_language)


def translate(message: str, /, locale: str | None = None, **kwargs: object) -> str:
    active = normalize_locale(locale) if locale else get_locale()
    text = _catalog(active).get(message, message)
    if kwargs:
        try:
            text = text.format(**kwargs)
        except KeyError, IndexError, ValueError:
            return text
    return text


# Shorthand used from templates.
t = translate
