import asyncio
from datetime import UTC, datetime

from sqlmodel import Session, not_, select

from app.internal.env_settings import Settings
from app.internal.models import Audiobook, EventEnum, Notification
from app.internal.notifications import send_all_notifications
from app.util.db import get_session
from app.util.log import logger


async def check_released_books(
    session: Session | None = None, now: datetime | None = None
) -> int:
    """Send onBookReleased notifications for requested books whose release date passed.

    Returns the number of books that were processed for notification.
    """
    if now is None:
        now = datetime.now(UTC)

    def _run(db: Session) -> list[str]:
        has_notifications = db.exec(
            select(Notification).where(
                Notification.event == EventEnum.on_book_released,
                Notification.enabled,
            )
        ).first()
        if not has_notifications:
            return []
        books = db.exec(
            select(Audiobook).where(
                not_(Audiobook.release_notified),
                Audiobook.release_date <= now,
            )
        ).all()
        processed: list[str] = []
        for book in books:
            if not book.requests:
                continue
            processed.append(book.asin)
        return processed

    if session is not None:
        asins = _run(session)
        target_session = session
    else:
        with next(get_session()) as db:
            asins = _run(db)
        target_session = None

    sent = 0
    for asin in asins:
        try:
            await send_all_notifications(EventEnum.on_book_released, asin)
        except Exception as e:
            logger.error(
                "Failed to send book released notification", asin=asin, error=str(e)
            )
        if target_session is not None:
            book = target_session.get(Audiobook, asin)
            if book:
                book.release_notified = True
                target_session.add(book)
                target_session.commit()
        else:
            with next(get_session()) as db:
                book = db.get(Audiobook, asin)
                if book:
                    book.release_notified = True
                    db.add(book)
                    db.commit()
        sent += 1
    return sent


async def release_check_loop():
    interval = Settings().app.release_check_interval_minutes
    if interval <= 0:
        return
    # Give the app a moment to finish startup before the first check.
    await asyncio.sleep(min(60, interval * 60))
    while True:
        try:
            count = await check_released_books()
            if count:
                logger.info("Processed released book notifications", count=count)
        except Exception as e:
            logger.error("Book release check failed", error=str(e))
        await asyncio.sleep(interval * 60)
