import json
from typing import Literal, cast

from sqlmodel import Session

from app.util.cache import StringConfigCache


class JellyfinMisconfigured(ValueError):
    pass


JellyfinConfigKey = Literal[
    "jellyfin_base_url",
    "jellyfin_api_key",
    "jellyfin_library_ids",
    "jellyfin_check_downloaded",
]


class JellyfinConfig(StringConfigCache[JellyfinConfigKey]):
    def is_valid(self, session: Session) -> bool:
        return (
            self.get_base_url(session) is not None
            and self.get_api_key(session) is not None
            and len(self.get_library_ids(session)) > 0
            and self.get_check_downloaded(session)
        )

    def raise_if_invalid(self, session: Session):
        if not self.get_base_url(session):
            raise JellyfinMisconfigured("Jellyfin base url not set")
        if not self.get_api_key(session):
            raise JellyfinMisconfigured("Jellyfin API key not set")
        if not self.get_library_ids(session):
            raise JellyfinMisconfigured("Jellyfin library not selected")
        if not self.get_check_downloaded(session):
            raise JellyfinMisconfigured("Jellyfin check-downloaded disabled")

    def get_base_url(self, session: Session) -> str | None:
        path = self.get(session, "jellyfin_base_url")
        if path:
            return path.rstrip("/")
        return None

    def set_base_url(self, session: Session, base_url: str):
        self.set(session, "jellyfin_base_url", base_url)

    def get_api_key(self, session: Session) -> str | None:
        return self.get(session, "jellyfin_api_key")

    def set_api_key(self, session: Session, api_key: str):
        self.set(session, "jellyfin_api_key", api_key)

    def get_library_ids(self, session: Session) -> list[str]:
        raw = self.get(session, "jellyfin_library_ids")
        if not raw:
            return []
        try:
            parsed = cast(object, json.loads(raw))
            if isinstance(parsed, list):
                return [
                    str(item)
                    for item in cast(list[object], parsed)
                    if isinstance(item, str) and item
                ]
        except ValueError:
            pass
        return []

    def set_library_ids(self, session: Session, library_ids: list[str]):
        ids = list(dict.fromkeys(lib for lib in library_ids if lib))
        self.set(session, "jellyfin_library_ids", json.dumps(ids))

    def get_check_downloaded(self, session: Session) -> bool:
        return bool(self.get_bool(session, "jellyfin_check_downloaded") or False)

    def set_check_downloaded(self, session: Session, enabled: bool):
        self.set_bool(session, "jellyfin_check_downloaded", enabled)


jellyfin_config = JellyfinConfig()
