from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from aiohttp import ClientSession
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.internal.jellyfin.client import (
    jellyfin_book_exists,
    jellyfin_get_libraries,
    jellyfin_trigger_scan,
)
from app.internal.models import Audiobook
from tests.http import json_object
from tests.mock_services import MockServer


def _book() -> Audiobook:
    return Audiobook(
        asin="B00TEST01",
        title="Test Book",
        subtitle=None,
        authors=["Mock Author"],
        narrators=[],
        cover_image=None,
        release_date=datetime(2024, 1, 1, tzinfo=UTC),
        runtime_length_min=60,
    )


def test_jellyfin_unconfigured(admin_client: TestClient) -> None:
    got = json_object(admin_client.get("/api/settings/jellyfin"))
    assert got["jellyfin_base_url"] == ""
    assert got["jellyfin_library_ids"] == []
    tested = admin_client.get("/api/settings/jellyfin/test-connection")
    assert tested.status_code == 400, tested.text


def test_jellyfin_settings_api(
    admin_client: TestClient,
    mock_server: MockServer,
    jellyfin_service: MockServer,
) -> None:
    _ = mock_server, jellyfin_service
    got = json_object(admin_client.get("/api/settings/jellyfin"))
    assert got["jellyfin_library_ids"] == ["jf-lib-1"]
    assert got["jellyfin_check_downloaded"] is True
    libraries = got["jellyfin_libraries"]
    assert isinstance(libraries, list)
    assert libraries[0]["ItemId"] == "jf-lib-1"

    response = admin_client.put(
        "/api/settings/jellyfin/libraries", json={"library_ids": ["jf-lib-1"]}
    )
    assert response.status_code == 204, response.text
    response = admin_client.put(
        "/api/settings/jellyfin/check-downloaded",
        json={"check_downloaded": True},
    )
    assert response.status_code == 204, response.text
    tested = admin_client.get("/api/settings/jellyfin/test-connection")
    assert tested.status_code == 200, tested.text
    body = json_object(tested)
    assert body["library_count"] == 1
    assert body["triggered_scan"] is True
    assert body["sample_items"] == ["Test Book"]


def test_jellyfin_page(admin_client: TestClient, jellyfin_service: MockServer) -> None:
    _ = jellyfin_service
    page = admin_client.get("/settings/jellyfin")
    assert page.status_code == 200
    assert "Jellyfin" in page.text
    assert "jf-lib-1" in page.text

    response = admin_client.put(
        "/settings/jellyfin/hx-check-downloaded", data={"check_downloaded": "true"}
    )
    assert response.status_code == 204
    got = json_object(admin_client.get("/api/settings/jellyfin"))
    assert got["jellyfin_check_downloaded"] is True


def test_jellyfin_client_exists_and_scan(
    db: Session, jellyfin_service: MockServer
) -> None:
    _ = jellyfin_service

    async def run() -> tuple[list[str], bool, bool]:
        async with ClientSession() as client_session:
            libraries = await jellyfin_get_libraries(db, client_session)
            exists = await jellyfin_book_exists(db, client_session, _book())
            scanned = await jellyfin_trigger_scan(db, client_session)
        return [lib.name for lib in libraries], exists, scanned

    names, exists, scanned = asyncio.run(run())
    assert names == ["Audiobooks"]
    assert exists is True
    assert scanned is True
