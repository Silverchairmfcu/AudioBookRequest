from __future__ import annotations

import asyncio
import posixpath

from aiohttp import ClientSession
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, TypeAdapter
from sqlmodel import Session

from app.internal.audiobookshelf.client import author_matches, normalize
from app.internal.jellyfin.config import jellyfin_config
from app.internal.models import Audiobook
from app.util.connection import USER_AGENT
from app.util.db import get_session
from app.util.log import logger


def _headers(session: Session) -> dict[str, str]:
    token = jellyfin_config.get_api_key(session)
    assert token is not None
    return {"X-Emby-Token": token, "User-Agent": USER_AGENT}


class JellyfinLibrary(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]
    item_id: str = Field(validation_alias=AliasChoices("ItemId", "itemId", "Id", "id"))
    name: str = Field(validation_alias=AliasChoices("Name", "name"))
    collection_type: str | None = Field(
        default=None, validation_alias=AliasChoices("CollectionType", "collectionType")
    )


class JellyfinNamed(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]
    name: str | None = Field(
        default=None, validation_alias=AliasChoices("Name", "name")
    )


class JellyfinPolicy(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]
    is_administrator: bool = Field(
        default=False,
        validation_alias=AliasChoices("IsAdministrator", "isAdministrator"),
    )


class JellyfinUser(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]
    user_id: str = Field(validation_alias=AliasChoices("Id", "id"))
    name: str | None = Field(
        default=None, validation_alias=AliasChoices("Name", "name")
    )
    policy: JellyfinPolicy | None = Field(
        default=None, validation_alias=AliasChoices("Policy", "policy")
    )


class JellyfinItem(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]
    item_id: str | None = Field(default=None, validation_alias=AliasChoices("Id", "id"))
    name: str | None = Field(
        default=None, validation_alias=AliasChoices("Name", "name")
    )
    item_type: str | None = Field(
        default=None, validation_alias=AliasChoices("Type", "type")
    )
    provider_ids: dict[str, object] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("ProviderIds", "providerIds"),
    )
    artists: list[str] = Field(
        default_factory=list, validation_alias=AliasChoices("Artists", "artists")
    )
    album_artist: str | None = Field(
        default=None, validation_alias=AliasChoices("AlbumArtist", "albumArtist")
    )
    album_artists: list[JellyfinNamed] = Field(
        default_factory=list,
        validation_alias=AliasChoices("AlbumArtists", "albumArtists"),
    )
    people: list[JellyfinNamed] = Field(
        default_factory=list, validation_alias=AliasChoices("People", "people")
    )


class _JellyfinItemsResponse(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]
    items: list[JellyfinItem] = Field(
        default_factory=list, validation_alias=AliasChoices("Items", "items")
    )


async def jellyfin_get_libraries(
    session: Session, client_session: ClientSession
) -> list[JellyfinLibrary]:
    base_url = jellyfin_config.get_base_url(session)
    if not base_url or not jellyfin_config.get_api_key(session):
        return []
    url = posixpath.join(base_url, "Library/VirtualFolders")
    try:
        async with client_session.get(url, headers=_headers(session)) as resp:
            if not resp.ok:
                logger.error(
                    "Jellyfin: failed to fetch libraries",
                    status=resp.status,
                    reason=resp.reason,
                )
                return []
            data = TypeAdapter(list[JellyfinLibrary]).validate_python(await resp.json())
            return data
    except Exception as e:
        logger.error("Jellyfin: exception fetching libraries", error=str(e))
        return []


async def _jellyfin_user_id(
    session: Session, client_session: ClientSession
) -> str | None:
    base_url = jellyfin_config.get_base_url(session)
    if not base_url:
        return None
    url = posixpath.join(base_url, "Users")
    try:
        async with client_session.get(url, headers=_headers(session)) as resp:
            if not resp.ok:
                logger.debug(
                    "Jellyfin: failed to fetch users",
                    status=resp.status,
                    reason=resp.reason,
                )
                return None
            users = TypeAdapter(list[JellyfinUser]).validate_python(await resp.json())
            for user in users:
                if user.policy and user.policy.is_administrator:
                    return user.user_id
            return users[0].user_id if users else None
    except Exception as e:
        logger.debug("Jellyfin: exception fetching users", error=str(e))
        return None


async def _jellyfin_query_items(
    session: Session,
    client_session: ClientSession,
    *,
    search_term: str | None = None,
    limit: int = 50,
) -> list[JellyfinItem]:
    base_url = jellyfin_config.get_base_url(session)
    library_ids = jellyfin_config.get_library_ids(session)
    if not base_url or not library_ids:
        return []
    user_id = await _jellyfin_user_id(session, client_session)
    if not user_id:
        return []
    items: list[JellyfinItem] = []
    for lib_id in library_ids:
        url = posixpath.join(base_url, f"Users/{user_id}/Items")
        params: dict[str, str] = {
            "recursive": "true",
            "includeItemTypes": "AudioBook,Book",
            "limit": str(limit),
            "parentId": lib_id,
            "fields": "ProviderIds,Artists,AlbumArtists,People",
        }
        if search_term:
            params["searchTerm"] = search_term
        try:
            async with client_session.get(
                url, headers=_headers(session), params=params
            ) as resp:
                if not resp.ok:
                    logger.debug(
                        "Jellyfin: item query failed",
                        status=resp.status,
                        reason=resp.reason,
                        library_id=lib_id,
                    )
                    continue
                payload = _JellyfinItemsResponse.model_validate(await resp.json())
                items.extend(payload.items)
        except Exception as e:
            logger.debug(
                "Jellyfin: exception querying items", error=str(e), library_id=lib_id
            )
            continue
        if len(items) >= limit:
            break
    return items[:limit]


async def jellyfin_list_library_items(
    session: Session, client_session: ClientSession, limit: int = 10
) -> list[JellyfinItem]:
    return await _jellyfin_query_items(session, client_session, limit=limit)


async def _jellyfin_search(
    session: Session, client_session: ClientSession, query: str
) -> list[JellyfinItem]:
    return await _jellyfin_query_items(
        session, client_session, search_term=query, limit=50
    )


async def jellyfin_book_exists(
    session: Session, client_session: ClientSession, book: Audiobook
) -> bool:
    candidates: list[JellyfinItem] = []
    if book.asin:
        candidates = await _jellyfin_search(session, client_session, book.asin)
    if not candidates:
        candidates = await _jellyfin_search(session, client_session, book.title)
    if not candidates:
        return False

    norm_title = normalize(book.title)
    norm_authors = {normalize(a) for a in book.authors}
    asin_lower = book.asin.lower() if book.asin else ""

    for item in candidates:
        if not item.name:
            continue
        provider_values = [str(v) for v in item.provider_ids.values()]
        if asin_lower and any(asin_lower in value.lower() for value in provider_values):
            return True
        if normalize(item.name) != norm_title:
            continue
        names = list(item.artists)
        if item.album_artist:
            names.append(item.album_artist)
        names.extend(a.name for a in item.album_artists if a.name)
        names.extend(p.name for p in item.people if p.name)
        names = [n for n in names if n]
        if not norm_authors or not names:
            return True
        if any(author_matches(name, norm_authors) for name in names):
            return True
    return False


async def jellyfin_mark_downloaded_flags(
    session: Session,
    client_session: ClientSession,
    books: list[Audiobook],
) -> None:
    if (
        not jellyfin_config.get_check_downloaded(session)
        or not jellyfin_config.get_base_url(session)
        or not jellyfin_config.get_api_key(session)
        or not jellyfin_config.get_library_ids(session)
    ):
        return
    to_check = [b for b in books if not b.fulfilled][:25]

    async def _check_and_mark(b: Audiobook):
        try:
            exists = await jellyfin_book_exists(session, client_session, b)
            logger.debug("Jellyfin: exist check", asin=b.asin, exists=exists)
            if exists:
                b.fulfilled = True
                session.add(b)
        except Exception as e:
            logger.debug("Jellyfin: failed exist check", asin=b.asin, error=str(e))

    await asyncio.gather(*[_check_and_mark(b) for b in to_check])
    session.commit()


async def jellyfin_trigger_scan(
    session: Session, client_session: ClientSession
) -> bool:
    base_url = jellyfin_config.get_base_url(session)
    if not base_url or not jellyfin_config.get_api_key(session):
        return False
    url = posixpath.join(base_url, "Library/Refresh")
    try:
        async with client_session.post(url, headers=_headers(session)) as resp:
            if not resp.ok:
                logger.warning(
                    "Jellyfin: failed to trigger scan",
                    status=resp.status,
                    reason=resp.reason,
                )
                return False
            return True
    except Exception as e:
        logger.warning("Jellyfin: exception triggering scan", error=str(e))
        return False


async def background_jellyfin_trigger_scan():
    with next(get_session()) as session:
        async with ClientSession() as client_session:
            logger.debug("Jellyfin: running background library scan trigger")
            success = await jellyfin_trigger_scan(session, client_session)
            logger.info(
                "Jellyfin: background library scan trigger complete", success=success
            )
