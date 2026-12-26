from collections.abc import Sequence
from typing import Literal, cast

from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import InstrumentedAttribute, selectinload
from sqlmodel import Session, asc, col, not_, select

from app.internal.models import (
    Audiobook,
    AudiobookRequest,
    AudiobookWishlistResult,
    ManualBookRequest,
    User,
)


class WishlistCounts(BaseModel):
    requests: int
    fulfilled: int
    manual: int


WishlistSort = Literal[
    "title",
    "author",
    "narrator",
    "release",
    "length",
    "requested",
    "requests",
]
SortOrder = Literal["asc", "desc"]


def get_wishlist_requesters(
    results: Sequence[AudiobookWishlistResult],
) -> list[str]:
    names = {request.user_username for result in results for request in result.requests}
    return sorted(names, key=str.lower)


def filter_and_sort_wishlist(
    results: Sequence[AudiobookWishlistResult],
    requested_by: str | None = None,
    sort: WishlistSort = "requested",
    order: SortOrder = "desc",
) -> list[AudiobookWishlistResult]:
    filtered = [
        result
        for result in results
        if requested_by is None
        or any(req.user_username == requested_by for req in result.requests)
    ]

    def key(result: AudiobookWishlistResult):
        book = result.book
        match sort:
            case "title":
                return (book.title or "").lower()
            case "author":
                return (book.authors[0] if book.authors else "").lower()
            case "narrator":
                return (book.narrators[0] if book.narrators else "").lower()
            case "release":
                return book.release_date
            case "length":
                return book.runtime_length_min
            case "requests":
                return result.amount_requested
            case _:
                return result.requested_at

    return sorted(filtered, key=key, reverse=order == "desc")


def get_wishlist_counts(session: Session, user: User | None = None) -> WishlistCounts:
    """
    If a non-admin user is given, only count requests for that user.
    Admins can see and get counts for all requests.
    """
    username = None if user is None or user.is_admin() else user.username

    rows = session.exec(
        select(Audiobook.fulfilled, func.count("*"))
        .where(not username or AudiobookRequest.user_username == username)
        .select_from(Audiobook)
        .join(AudiobookRequest)
        .group_by(col(Audiobook.fulfilled))
    ).all()
    requests = 0
    fulfilled = 0
    for fulfilled_status, count in rows:
        if fulfilled_status:
            fulfilled = count
        else:
            requests = count

    manual = session.exec(
        select(func.count())
        .select_from(ManualBookRequest)
        .where(
            not username or ManualBookRequest.user_username == username,
            col(ManualBookRequest.user_username).is_not(None),
        )
    ).one()

    return WishlistCounts(
        requests=requests,
        fulfilled=fulfilled,
        manual=manual,
    )


def get_wishlist_results(
    session: Session,
    username: str | None = None,
    response_type: Literal["all", "fulfilled", "not_fulfilled"] = "all",
) -> list[AudiobookWishlistResult]:
    """
    Gets the books that have been requested. If a username is given only the books requested by that
    user are returned. If no username is given, all book requests are returned.
    """
    match response_type:
        case "fulfilled":
            clause = Audiobook.fulfilled
        case "not_fulfilled":
            clause = not_(Audiobook.fulfilled)
        case _:
            clause = True

    results = session.exec(
        select(Audiobook)
        .where(
            clause,
            col(Audiobook.asin).in_(
                select(AudiobookRequest.asin).where(
                    not username or AudiobookRequest.user_username == username
                )
            ),
        )
        .options(
            selectinload(
                cast(
                    InstrumentedAttribute[list[AudiobookRequest]],
                    cast(object, Audiobook.requests),
                )
            )
        )
    ).all()

    return [
        AudiobookWishlistResult(
            book=book,
            requests=book.requests,
        )
        for book in results
    ]


def get_all_manual_requests(
    session: Session, user: User
) -> Sequence[ManualBookRequest]:
    return session.exec(
        select(ManualBookRequest)
        .where(
            user.is_admin() or ManualBookRequest.user_username == user.username,
            col(ManualBookRequest.user_username).is_not(None),
        )
        .order_by(asc(ManualBookRequest.fulfilled))
    ).all()
