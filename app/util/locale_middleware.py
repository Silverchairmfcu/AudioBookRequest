"""Request middleware that sets the UI locale for the current request.

Runs inside the session middleware so it can look up the logged-in user's
language setting. Falls back to the browser's Accept-Language header for
anonymous pages (login, init) and for users without a language set.
"""

from __future__ import annotations

from typing import cast, final

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.internal.models import User
from app.util.db import get_session
from app.util.i18n import (
    locale_from_accept_language,
    use_locale,
    user_locale,
)


@final
class LocaleMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = cast("str", scope.get("path", ""))
        if "/static/" in path or path.endswith("/static"):
            await self.app(scope, receive, send)
            return

        locale: str | None = None
        session = cast("dict[str, object] | None", scope.get("session"))
        if session is not None:
            username = session.get("sub")
            if isinstance(username, str) and username:
                with next(get_session()) as db:
                    user = db.get(User, username)
                    if user:
                        locale = user_locale(user)

        if locale is None:
            headers = Headers(scope=scope)
            locale = locale_from_accept_language(headers.get("accept-language"))

        with use_locale(locale):
            await self.app(scope, receive, send)
