from sqlmodel import Session

from app.internal.auth.authentication import DetailedUser
from app.internal.db_queries import (
    SortOrder,
    WishlistSort,
    filter_and_sort_wishlist,
    get_wishlist_requesters,
    get_wishlist_results,
)


def wishlist_context(
    session: Session,
    user: DetailedUser,
    response_type: str,
    requested_by: str | None,
    sort: WishlistSort,
    order: SortOrder,
):
    username = None if user.is_admin() else user.username
    all_results = get_wishlist_results(session, username, response_type)  # pyright: ignore[reportArgumentType]
    requesters = get_wishlist_requesters(all_results)
    effective_requested_by = requested_by if user.is_admin() else None
    results = filter_and_sort_wishlist(
        all_results,
        effective_requested_by,
        sort,
        order,
    )
    return results, requesters, effective_requested_by
