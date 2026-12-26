from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import cast

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.internal.models import (
    Audiobook,
    AudiobookRequest,
    EventEnum,
    Notification,
    NotificationBodyTypeEnum,
)
from app.internal.release_checker import check_released_books
from tests.http import json_object
from tests.mock_services import MockServer


def _book(asin: str, release_date: datetime) -> Audiobook:
    return Audiobook(
        asin=asin,
        title="New Release",
        subtitle=None,
        authors=["Author"],
        narrators=[],
        cover_image=None,
        release_date=release_date,
        runtime_length_min=60,
        fulfilled=False,
    )


def _notification(mock_server: MockServer) -> Notification:
    return Notification(
        name="released",
        url=f"{mock_server.base_url}/notify/hook",
        headers={},
        event=EventEnum.on_book_released,
        body_type=NotificationBodyTypeEnum.json,
        body='{"event": "{eventType}", "title": "{bookTitle}", "asin": "{bookASIN}"}',
        enabled=True,
    )


def test_release_notification_sent_once(db: Session, mock_server: MockServer) -> None:
    now = datetime.now(UTC)
    db.add(_book("BREL0001", now - timedelta(days=1)))
    db.add(AudiobookRequest(asin="BREL0001", user_username="trusted"))
    db.add(_notification(mock_server))
    db.commit()

    assert asyncio.run(check_released_books()) == 1
    posts = mock_server.requests_to("/notify/hook")
    assert len(posts) == 1
    body = cast("dict[str, object]", json.loads(posts[0]["body"]))
    assert body == {
        "event": "onBookReleased",
        "title": "New Release",
        "asin": "BREL0001",
    }

    db.expire_all()
    book = db.get(Audiobook, "BREL0001")
    assert book is not None and book.release_notified is True

    assert asyncio.run(check_released_books()) == 0
    assert len(mock_server.requests_to("/notify/hook")) == 1


def test_future_release_is_not_notified(db: Session, mock_server: MockServer) -> None:
    now = datetime.now(UTC)
    db.add(_book("BFUT0001", now + timedelta(days=2)))
    db.add(AudiobookRequest(asin="BFUT0001", user_username="trusted"))
    db.add(_notification(mock_server))
    db.commit()

    assert asyncio.run(check_released_books()) == 0
    db.expire_all()
    book = db.get(Audiobook, "BFUT0001")
    assert book is not None and book.release_notified is False
    assert mock_server.requests_to("/notify/hook") == []


def test_release_without_requests_is_skipped(
    db: Session, mock_server: MockServer
) -> None:
    now = datetime.now(UTC)
    db.add(_book("BNREQ001", now - timedelta(days=1)))
    db.add(_notification(mock_server))
    db.commit()

    assert asyncio.run(check_released_books()) == 0
    assert mock_server.requests_to("/notify/hook") == []


def test_requesting_already_released_book_marks_notified(
    admin_client: TestClient, db: Session
) -> None:
    db.add(_book("BREL0002", datetime.now(UTC) - timedelta(days=3)))
    db.commit()

    response = admin_client.post("/api/requests/BREL0002")
    assert response.status_code == 200, response.text
    db.expire_all()
    book = db.get(Audiobook, "BREL0002")
    assert book is not None and book.release_notified is True


def test_notification_api_accepts_book_released_event(
    admin_client: TestClient, mock_server: MockServer
) -> None:
    created = admin_client.post(
        "/api/settings/notifications",
        json={
            "name": "released",
            "url": f"{mock_server.base_url}/notify/hook",
            "event_type": "onBookReleased",
            "body": "hello",
            "body_type": "text",
            "headers": "{}",
        },
    )
    assert created.status_code == 200, created.text
    assert json_object(created)["event"] == "onBookReleased"
