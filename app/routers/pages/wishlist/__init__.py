from typing import Annotated

from aiohttp import ClientSession
from fastapi import APIRouter, Depends, Form, Security
from sqlmodel import Session

from app.internal.auth.authentication import ABRAuth, DetailedUser
from app.internal.db_queries import (
    SortOrder,
    WishlistSort,
    get_wishlist_counts,
)
from app.internal.download_backend import get_download_backend
from app.internal.models import GroupEnum
from app.routers.api.requests import (
    AdminNote,
    start_auto_download_endpoint,
    update_request_note,
)
from app.routers.api.requests import (
    delete_request as api_delete_request,
)
from app.util.connection import get_connection
from app.util.db import get_session
from app.util.templates import catalog_response

from . import fulfilled, manual, sources
from .common import wishlist_context

router = APIRouter(prefix="/wishlist")

router.include_router(fulfilled.router)
router.include_router(manual.router)
router.include_router(sources.router)


@router.get("")
async def wishlist(
    session: Annotated[Session, Depends(get_session)],
    user: Annotated[DetailedUser, Security(ABRAuth())],
    requested_by: str | None = None,
    sort: WishlistSort = "requested",
    order: SortOrder = "desc",
):
    results, requesters, requested_by = wishlist_context(
        session, user, "not_fulfilled", requested_by, sort, order
    )
    counts = get_wishlist_counts(session, user)
    return catalog_response(
        "Wishlist.Index",
        user=user,
        results=results,
        counts=counts,
        show_sources=get_download_backend(session) == "prowlarr",
        requesters=requesters,
        sort=sort,
        order=order,
        requested_by=requested_by,
    )


@router.post("/hx-auto-download/{asin}")
async def start_auto_download(
    asin: str,
    session: Annotated[Session, Depends(get_session)],
    client_session: Annotated[ClientSession, Depends(get_connection)],
    user: Annotated[DetailedUser, Security(ABRAuth(GroupEnum.trusted))],
    requested_by: str | None = None,
    sort: WishlistSort = "requested",
    order: SortOrder = "desc",
):
    await start_auto_download_endpoint(asin, session, client_session, user)
    results, requesters, requested_by = wishlist_context(
        session, user, "not_fulfilled", requested_by, sort, order
    )
    counts = get_wishlist_counts(session, user)

    return catalog_response(
        "Wishlist.Wishlist",
        user=user,
        results=results,
        page="wishlist",
        counts=counts,
        show_sources=get_download_backend(session) == "prowlarr",
        update_tablist=True,
        requesters=requesters,
        sort=sort,
        order=order,
        requested_by=requested_by,
    )


@router.put("/hx-note/{asin}")
async def update_note(
    asin: str,
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(ABRAuth(GroupEnum.admin))],
    note: Annotated[str, Form()] = "",
    requested_by: str | None = None,
    sort: WishlistSort = "requested",
    order: SortOrder = "desc",
):
    await update_request_note(asin, AdminNote(note=note), session, admin_user)

    results, requesters, requested_by = wishlist_context(
        session, admin_user, "not_fulfilled", requested_by, sort, order
    )
    counts = get_wishlist_counts(session, admin_user)

    return catalog_response(
        "Wishlist.Wishlist",
        user=admin_user,
        results=results,
        page="wishlist",
        counts=counts,
        show_sources=get_download_backend(session) == "prowlarr",
        update_tablist=True,
        requesters=requesters,
        sort=sort,
        order=order,
        requested_by=requested_by,
    )


@router.delete("/hx-delete/{asin}")
async def delete_request(
    asin: str,
    session: Annotated[Session, Depends(get_session)],
    user: Annotated[DetailedUser, Security(ABRAuth())],
    fulfilled: bool | None = None,
    requested_by: str | None = None,
    sort: WishlistSort = "requested",
    order: SortOrder = "desc",
):
    await api_delete_request(asin, session, user)

    counts = get_wishlist_counts(session, user)
    response_type = "fulfilled" if fulfilled else "not_fulfilled"
    results, requesters, requested_by = wishlist_context(
        session, user, response_type, requested_by, sort, order
    )
    return catalog_response(
        "Wishlist.Wishlist",
        user=user,
        results=results,
        page="fulfilled" if fulfilled else "wishlist",
        counts=counts,
        show_sources=get_download_backend(session) == "prowlarr",
        update_tablist=True,
        requesters=requesters,
        sort=sort,
        order=order,
        requested_by=requested_by,
    )
