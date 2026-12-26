from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Security
from sqlmodel import Session

from app.internal.audiobookshelf.client import background_abs_trigger_scan
from app.internal.audiobookshelf.config import abs_config
from app.internal.auth.authentication import ABRAuth, DetailedUser
from app.internal.db_queries import SortOrder, WishlistSort, get_wishlist_counts
from app.internal.download_backend import get_download_backend
from app.internal.jellyfin.client import background_jellyfin_trigger_scan
from app.internal.jellyfin.config import jellyfin_config
from app.internal.models import GroupEnum
from app.routers.api.requests import mark_fulfilled as api_mark_fulfilled
from app.util.db import get_session
from app.util.templates import catalog_response

from .common import wishlist_context

router = APIRouter(prefix="/fulfilled")


@router.get("")
async def fulfilled(
    session: Annotated[Session, Depends(get_session)],
    user: Annotated[DetailedUser, Security(ABRAuth())],
    requested_by: str | None = None,
    sort: WishlistSort = "requested",
    order: SortOrder = "desc",
):
    results, requesters, requested_by = wishlist_context(
        session, user, "fulfilled", requested_by, sort, order
    )
    counts = get_wishlist_counts(session, user)
    return catalog_response(
        "Wishlist.Fulfilled",
        user=user,
        results=results,
        counts=counts,
        show_sources=get_download_backend(session) == "prowlarr",
        requesters=requesters,
        sort=sort,
        order=order,
        requested_by=requested_by,
    )


@router.patch("/hx-add/{asin}")
async def update_fulfilled(
    asin: str,
    session: Annotated[Session, Depends(get_session)],
    background_task: BackgroundTasks,
    admin_user: Annotated[DetailedUser, Security(ABRAuth(GroupEnum.admin))],
    requested_by: str | None = None,
    sort: WishlistSort = "requested",
    order: SortOrder = "desc",
):
    await api_mark_fulfilled(asin, session, background_task, admin_user)

    results, requesters, requested_by = wishlist_context(
        session, admin_user, "not_fulfilled", requested_by, sort, order
    )
    counts = get_wishlist_counts(session, admin_user)

    if abs_config.is_valid(session):
        background_task.add_task(background_abs_trigger_scan)
    if jellyfin_config.is_valid(session):
        background_task.add_task(background_jellyfin_trigger_scan)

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
