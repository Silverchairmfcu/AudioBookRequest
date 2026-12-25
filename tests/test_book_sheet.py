from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.internal.audible import detail as detail_module
from app.internal.audible.detail import AudibleDetailResponse, strip_html
from app.internal.models import Audiobook, BookDetail
from tests.constants import ASIN


def test_strip_html_plain_text() -> None:
    assert strip_html("<p>Hello <b>world</b></p>") == "Hello world"
    assert strip_html("  ") is None
    assert strip_html(None) is None


def test_detail_response_parsing() -> None:
    payload = {
        "product": {
            "asin": "B0X",
            "title": "Test",
            "release_date": "2021-05-04T07:00:00Z",
            "short_description": "Kurztext",
            "merchandising_summary": "<p>Langer Text</p>",
            "series": [{"title": "Reihe", "sequence": "2"}],
            "category_ladders": [
                {"ladder": [{"name": "Krimis & Thriller"}, {"name": "Thriller"}]}
            ],
        }
    }
    product = AudibleDetailResponse.model_validate(payload).product
    assert product.summary_text() == "Kurztext"
    assert product.series_list() == [{"title": "Reihe", "sequence": "2"}]
    assert product.category_list() == ["Krimis & Thriller / Thriller"]


def test_book_detail_endpoint_uses_cache(admin_client: TestClient, db: Session) -> None:
    db.add(
        BookDetail(
            asin=ASIN,
            summary="Ein Testtext",
            series=[{"title": "Reihe", "sequence": "1"}],
            categories=["Krimis & Thriller / Thriller"],
            fetched_at=datetime.now(UTC),
        )
    )
    db.commit()

    response = admin_client.get(f"/book/{ASIN}/detail")
    assert response.status_code == 200
    assert "Ein Testtext" in response.text
    assert "Reihe" in response.text
    assert "Thriller" in response.text


def test_book_detail_endpoint_empty_state(
    admin_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_fetch(*_args: object, **_kwargs: object) -> None:
        return None

    monkeypatch.setattr(detail_module, "fetch_book_detail", fake_fetch)
    response = admin_client.get(f"/book/{ASIN}/detail")
    assert response.status_code == 200
    assert "No description available" in response.text


def test_book_similar_endpoint_empty(
    admin_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.routers.pages import book as book_router

    async def fake_similar(**_kwargs: object) -> list[Audiobook]:
        return []

    monkeypatch.setattr(book_router, "list_similar_audible_books", fake_similar)
    response = admin_client.get(f"/book/{ASIN}/similar")
    assert response.status_code == 200
    assert "No similar audiobooks found" in response.text


def test_book_similar_endpoint_renders_cards(
    admin_client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.routers.pages import book as book_router

    book = db.get(Audiobook, ASIN)
    assert book is not None

    async def fake_similar(**_kwargs: object) -> list[Audiobook]:
        return [book]

    monkeypatch.setattr(book_router, "list_similar_audible_books", fake_similar)
    response = admin_client.get("/book/B00SIMILAR/similar")
    assert response.status_code == 200
    assert "Test Book" in response.text
    assert "Mock Author" in response.text


def test_home_page_renders_book_sheet_with_search_chips(
    admin_client: TestClient,
) -> None:
    response = admin_client.get("/hx-popular")
    assert response.status_code == 200
    assert 'id="bookSheet' + ASIN + '"' in response.text
    assert "All books by Mock Author" in response.text
    assert "More from Mock Narrator" in response.text
    assert "View on Audible" in response.text
    assert "Similar audiobooks" in response.text
    assert "/search?q=Mock%20Author" in response.text


def test_request_from_sheet_returns_actions_and_event(
    admin_client: TestClient,
) -> None:
    response = admin_client.post(
        f"/request/hx-add/{ASIN}?sheet=1",
        data={"region": "us"},
    )
    assert response.status_code == 200, response.text
    assert "sheet-actions" in response.text
    assert "Already requested" in response.text
    assert "book-requested" in response.headers["HX-Trigger"]
