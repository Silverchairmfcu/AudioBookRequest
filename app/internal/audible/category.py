import asyncio
import json
from collections.abc import Awaitable
from typing import cast

from aiohttp import ClientSession
from pydantic import BaseModel
from sqlmodel import Session, select

from app.internal.audible.search import AudibleSortBy, search_audible_books
from app.internal.audible.types import audible_region_type
from app.internal.env_settings import Settings
from app.internal.models import Audiobook, AudiobookRequest, AudiobookWithRequests
from app.util.log import logger


class HomeCategory(BaseModel):
    key: str
    title: str
    terms: list[str]
    query: str
    sort_by: AudibleSortBy = "Relevance"


_DEFAULT_CATEGORIES: list[HomeCategory] = [
    HomeCategory(
        key="trending",
        title="Trending This Week",
        terms=["bestseller", "fiction", "thriller", "fantasy"],
        query="bestseller",
        sort_by="BestSellers",
    ),
    HomeCategory(
        key="fiction",
        title="Fiction & Literature",
        terms=["fiction", "literature", "novel"],
        query="fiction",
    ),
    HomeCategory(
        key="scifi_fantasy",
        title="Sci-Fi & Fantasy",
        terms=["science fiction", "fantasy"],
        query="science fiction fantasy",
    ),
    HomeCategory(
        key="mystery_thriller",
        title="Mystery & Thriller",
        terms=["mystery", "thriller", "crime"],
        query="mystery thriller",
    ),
    HomeCategory(
        key="romance",
        title="Romance",
        terms=["romance", "love story"],
        query="romance",
    ),
    HomeCategory(
        key="biography",
        title="Biography & History",
        terms=["biography", "memoir", "history"],
        query="biography",
    ),
    HomeCategory(
        key="business",
        title="Business & Self-Help",
        terms=["business", "leadership", "self help"],
        query="business",
    ),
    HomeCategory(
        key="science",
        title="Science & Technology",
        terms=["science", "technology", "psychology"],
        query="science",
    ),
    HomeCategory(
        key="kids",
        title="Kids & Young Adult",
        terms=["children", "young adult", "kids"],
        query="children",
    ),
    HomeCategory(
        key="recent_releases",
        title="New Releases",
        terms=["new release", "2026", "2025"],
        query="new release",
        sort_by="ReleaseDate",
    ),
]

_DEFAULT_KEYS = [
    "trending",
    "fiction",
    "scifi_fantasy",
    "mystery_thriller",
    "biography",
    "business",
    "science",
    "recent_releases",
]


def _custom_categories() -> list[HomeCategory]:
    raw = Settings().app.home_custom_categories.strip()
    if not raw:
        return []
    try:
        parsed = cast(object, json.loads(raw))
        if not isinstance(parsed, list):
            raise TypeError("expected a JSON list")
        custom: list[HomeCategory] = []
        for entry in cast(list[object], parsed):
            if not isinstance(entry, dict):
                continue
            custom.append(HomeCategory.model_validate(cast(dict[str, object], entry)))
        return custom
    except Exception as e:
        logger.error("Invalid home_custom_categories setting", error=str(e))
        return []


def get_home_categories() -> list[HomeCategory]:
    """Return the categories shown on the home page, in display order.

    ``ABR_APP__HOME_CATEGORIES`` selects and orders built-in or custom keys.
    ``ABR_APP__HOME_CUSTOM_CATEGORIES`` adds definitions as a JSON list with
    key, title, terms, query and optional sort_by (Relevance, BestSellers,
    ReleaseDate).
    """
    builtin = {category.key: category for category in _DEFAULT_CATEGORIES}
    custom = {category.key: category for category in _custom_categories()}
    all_categories = builtin | custom
    selected = [
        key.strip() for key in Settings().app.home_categories.split(",") if key.strip()
    ]
    if not selected:
        selected = list(_DEFAULT_KEYS) + [
            key for key in custom if key not in _DEFAULT_KEYS
        ]
    categories: list[HomeCategory] = []
    for key in selected:
        category = all_categories.get(key)
        if category is None:
            logger.warning("Unknown home category", key=key)
            continue
        categories.append(category)
    return categories


def get_home_category_sections() -> list[dict[str, str]]:
    return [
        {"key": category.key, "title": category.title, "query": category.query}
        for category in get_home_categories()
    ]


async def list_combined_audible_books(
    session: Session,
    client_session: ClientSession,
    search_terms: list[str],
    num_results: int = 20,
    audible_region: audible_region_type | None = None,
    exclude_requested_username: str | None = None,
    language: str | None = None,
    sort_by: AudibleSortBy = "Relevance",
) -> list[AudiobookWithRequests]:
    all_books: list[Audiobook] = []
    if not search_terms:
        return []
    books_per_term = max(1, num_results // len(search_terms))

    if exclude_requested_username:
        requested_asins = set(
            session.exec(
                select(AudiobookRequest.asin).where(
                    AudiobookRequest.user_username == exclude_requested_username
                )
            ).all()
        )
    else:
        requested_asins = set[str]()

    for term in search_terms:
        logger.debug("Searching for term", term=term)
        try:
            # Use the existing search function
            term_books = await search_audible_books(
                client_session=client_session,
                query=term,
                num_results=books_per_term,
                page=0,
                audible_region=audible_region,
                language=language,
                sort_by=sort_by,
            )

            # Add unique books only
            for book in term_books:
                if (
                    book.asin not in requested_asins
                    and book not in all_books
                    and len(all_books) < num_results
                ):
                    all_books.append(book)

            logger.debug(
                "Found books for term",
                term=term,
                found=len(term_books),
                total_collected=len(all_books),
            )
            if len(all_books) >= num_results:
                break
        except Exception as e:
            logger.warning("Failed to search for popular term", term=term, error=str(e))
            continue

    logger.info(
        "Fetched popular books using search terms",
        search_terms=search_terms,
        total_found=len(all_books),
    )
    books = [
        AudiobookWithRequests(
            book=book,
            requests=book.requests,
            username=exclude_requested_username,
        )
        for book in all_books
    ]

    return books


async def list_category_audible_books(
    session: Session,
    client_session: ClientSession,
    audible_region: audible_region_type | None = None,
    excluded_requested_username: str | None = None,
    language: str | None = None,
) -> dict[str, list[AudiobookWithRequests]]:
    categories = get_home_categories()
    recommendations: dict[str, list[AudiobookWithRequests]] = {}

    async def _fetch_category(category: HomeCategory):
        books = await list_combined_audible_books(
            session,
            client_session,
            category.terms,
            audible_region=audible_region,
            exclude_requested_username=excluded_requested_username,
            language=language,
            sort_by=category.sort_by,
        )

        recommendations[category.key] = books

    coros: list[Awaitable[None]] = [
        _fetch_category(category) for category in categories
    ]
    await asyncio.gather(*coros)

    for v in recommendations.values():
        for b in v:
            for r in b.book.requests:
                session.refresh(r)

    return recommendations
