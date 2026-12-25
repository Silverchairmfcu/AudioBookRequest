from __future__ import annotations

import json
from collections.abc import Mapping
from types import SimpleNamespace
from typing import cast

from fastapi.testclient import TestClient

from app.util.i18n import (
    get_locale,
    locale_for_language,
    locale_from_accept_language,
    resolve_locale,
    translate,
    use_locale,
    user_locale,
)


def test_translate_known_and_fallback() -> None:
    assert translate("Discover") == "Discover"
    with use_locale("de"):
        assert get_locale() == "de"
        assert translate("Discover") == "Entdecken"
        assert (
            translate("Welcome, {username}!", username="felix")
            == "Willkommen, felix!"
        )
        assert translate("unknown key") == "unknown key"
    assert get_locale() == "en"


def test_translate_explicit_locale() -> None:
    assert translate("Discover", locale="de") == "Entdecken"
    assert translate("Discover", locale="en") == "Discover"
    assert translate("Discover", locale="de-DE") == "Entdecken"


def test_locale_resolution() -> None:
    assert locale_for_language("german") == "de"
    assert locale_for_language("German") == "de"
    assert locale_for_language("english") == "en"
    assert locale_for_language("french") is None
    assert locale_for_language(None) is None

    assert resolve_locale("german") == "de"
    assert resolve_locale("english") == "en"
    assert resolve_locale("french") == "en"
    assert resolve_locale(None, "de-DE,de;q=0.9,en;q=0.8") == "de"
    assert locale_from_accept_language("fr-FR,fr;q=0.9") == "en"
    assert locale_from_accept_language(None) == "en"

    assert user_locale(SimpleNamespace(language=None)) is None
    assert user_locale(SimpleNamespace(language="german")) == "de"
    assert user_locale(SimpleNamespace(language="french")) == "en"


def test_home_page_is_german_for_german_user(admin_client: TestClient) -> None:
    response = admin_client.put(
        "/api/settings/account/language", json={"language": "german"}
    )
    assert response.status_code == 204, response.text

    page = admin_client.get("/")
    assert page.status_code == 200
    assert 'lang="de"' in page.text
    assert "Entdecken" in page.text
    assert "Willkommen, root!" in page.text
    assert "Hörbücher suchen…" in page.text
    assert "Discover" not in page.text
    assert "Welcome," not in page.text


def test_home_page_is_english_for_english_user(admin_client: TestClient) -> None:
    response = admin_client.put(
        "/api/settings/account/language", json={"language": "english"}
    )
    assert response.status_code == 204, response.text

    page = admin_client.get("/")
    assert "Discover" in page.text
    assert "Welcome, root!" in page.text
    assert "Entdecken" not in page.text


def test_accept_language_fallback_when_no_language_set(
    admin_client: TestClient,
) -> None:
    page = admin_client.get("/", headers={"Accept-Language": "de-DE,de;q=0.9"})
    assert "Entdecken" in page.text
    assert "Discover" not in page.text


def test_wishlist_and_settings_pages_translated(admin_client: TestClient) -> None:
    admin_client.put("/api/settings/account/language", json={"language": "german"})

    wishlist = admin_client.get("/wishlist")
    assert "Wunschliste" in wishlist.text
    assert "Wünsche" in wishlist.text
    assert "Erfüllt" in wishlist.text

    settings = admin_client.get("/settings/account")
    assert "Sprache" in settings.text
    assert "Bevorzugte Sprache" in settings.text
    assert "Deutsch" in settings.text
    assert "Speichern" not in settings.text or "Sprache speichern" in settings.text


def _toast_message(headers: Mapping[str, str]) -> str:
    payload = cast(
        "dict[str, dict[str, str]]", json.loads(headers["HX-Trigger"])
    )
    return payload["toast"]["message"]


def test_language_update_response_is_translated(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/settings/account/hx-language", data={"language": "german"}
    )
    assert response.status_code == 200, response.text
    assert _toast_message(response.headers) == "Sprache aktualisiert"
    assert "Bevorzugte Sprache" in response.text

    response = admin_client.post(
        "/settings/account/hx-language", data={"language": "english"}
    )
    assert _toast_message(response.headers) == "Language updated"
    assert "Preferred language" in response.text


def test_invalid_language_error_is_translated(admin_client: TestClient) -> None:
    admin_client.put("/api/settings/account/language", json={"language": "german"})

    response = admin_client.post(
        "/settings/account/hx-language", data={"language": "klingon"}
    )
    assert response.status_code == 200
    assert "Nicht unterst" in response.text
