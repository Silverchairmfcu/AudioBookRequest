from typing import Annotated

from aiohttp import ClientSession
from fastapi import APIRouter, Depends, Security
from sqlmodel import Session

from app.internal.audible.detail import get_book_detail
from app.internal.audible.search import upsert_books
from app.internal.audible.similar import list_similar_audible_books
from app.internal.audible.types import audible_region_type, get_region_from_settings
from app.internal.audiobookshelf.client import abs_mark_downloaded_flags
from app.internal.auth.authentication import ABRAuth, DetailedUser
from app.internal.jellyfin.client import jellyfin_mark_downloaded_flags
from app.internal.models import AudiobookWithRequests, GroupEnum
from app.internal.ranking.quality import quality_config
from app.util.connection import get_connection
from app.util.db import get_session
from app.util.templates import catalog_response

router = APIRouter(prefix="/book")


@router.get("/{asin}/detail")
async def book_detail(
    asin: str,
    session: Annotated[Session, Depends(get_session)],
    client_session: Annotated[ClientSession, Depends(get_connection)],
    user: Annotated[DetailedUser, Security(ABRAuth())],
    region: audible_region_type | None = None,
):
    detail = await get_book_detail(session, client_session, asin, region)
    return catalog_response("BookSheetDetail", detail=detail, user=user)


@router.get("/{asin}/similar")
async def book_similar(
    asin: str,
    session: Annotated[Session, Depends(get_session)],
    client_session: Annotated[ClientSession, Depends(get_connection)],
    user: Annotated[DetailedUser, Security(ABRAuth())],
    region: audible_region_type | None = None,
):
    if region is None:
        region = get_region_from_settings()
    books = await list_similar_audible_books(
        session=session,
        client_session=client_session,
        asin=asin,
        num_results=8,
        audible_region=region,
        language=user.language,
    )
    merged = upsert_books(session, books)
    await abs_mark_downloaded_flags(session, client_session, merged)
    await jellyfin_mark_downloaded_flags(session, client_session, merged)

    items = [
        AudiobookWithRequests(
            book=book,
            requests=book.requests,
            username=user.username,
        )
        for book in merged
        if book.asin != asin
    ]

    return catalog_response(
        "BookSheetSimilar",
        books=items,
        user=user,
        region=region,
        auto_start_download=quality_config.get_auto_download(session)
        and user.is_above(GroupEnum.trusted),
    )
