from typing import Annotated

from aiohttp import ClientSession
from fastapi import APIRouter, Depends, HTTPException, Request, Response, Security
from pydantic import BaseModel
from sqlmodel import Session

from app.internal.auth.authentication import AnyAuth, DetailedUser
from app.internal.jellyfin.client import (
    jellyfin_get_libraries,
    jellyfin_list_library_items,
    jellyfin_trigger_scan,
)
from app.internal.jellyfin.config import JellyfinMisconfigured, jellyfin_config
from app.internal.models import GroupEnum
from app.util.connection import get_connection
from app.util.db import get_session
from app.util.log import logger
from app.util.request import form_or_json_openapi, model_from_request

router = APIRouter(prefix="/jellyfin")


class JellyfinResponse(BaseModel):
    jellyfin_base_url: str
    jellyfin_api_key: str
    jellyfin_library_ids: list[str] = []
    jellyfin_check_downloaded: bool
    jellyfin_libraries: list[dict[str, object]] = []


@router.get("", response_model=JellyfinResponse)
async def read_jellyfin(
    session: Annotated[Session, Depends(get_session)],
    client_session: Annotated[ClientSession, Depends(get_connection)],
    admin_user: Annotated[DetailedUser, Security(AnyAuth(GroupEnum.admin))],
):
    _ = admin_user
    base_url = jellyfin_config.get_base_url(session) or ""
    api_key = jellyfin_config.get_api_key(session) or ""
    library_ids = jellyfin_config.get_library_ids(session)
    check_downloaded = jellyfin_config.get_check_downloaded(session)
    libraries: list[dict[str, object]] = []
    if base_url and api_key:
        libraries = [
            {
                "ItemId": lib.item_id,
                "Name": lib.name,
                "CollectionType": lib.collection_type,
            }
            for lib in await jellyfin_get_libraries(session, client_session)
        ]

    return JellyfinResponse(
        jellyfin_base_url=base_url,
        jellyfin_api_key=api_key,
        jellyfin_library_ids=library_ids,
        jellyfin_check_downloaded=check_downloaded,
        jellyfin_libraries=libraries,
    )


class UpdateJellyfinBaseUrl(BaseModel):
    base_url: str


@router.put(
    "/base-url",
    status_code=204,
    openapi_extra=form_or_json_openapi(UpdateJellyfinBaseUrl),
)
async def update_jellyfin_base_url(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(AnyAuth(GroupEnum.admin))],
):
    _ = admin_user
    body = await model_from_request(request, UpdateJellyfinBaseUrl)
    jellyfin_config.set_base_url(session, body.base_url)
    return Response(status_code=204)


class UpdateJellyfinApiKey(BaseModel):
    api_token: str


@router.put(
    "/api-key",
    status_code=204,
    openapi_extra=form_or_json_openapi(UpdateJellyfinApiKey),
)
async def update_jellyfin_api_key(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(AnyAuth(GroupEnum.admin))],
):
    _ = admin_user
    body = await model_from_request(request, UpdateJellyfinApiKey)
    jellyfin_config.set_api_key(session, body.api_token)
    return Response(status_code=204)


class UpdateJellyfinLibraries(BaseModel):
    library_ids: list[str] = []


@router.put(
    "/libraries",
    status_code=204,
    openapi_extra=form_or_json_openapi(UpdateJellyfinLibraries),
)
async def update_jellyfin_libraries(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(AnyAuth(GroupEnum.admin))],
):
    _ = admin_user
    body = await model_from_request(request, UpdateJellyfinLibraries)
    jellyfin_config.set_library_ids(session, body.library_ids)
    return Response(status_code=204)


class UpdateJellyfinCheckDownloaded(BaseModel):
    check_downloaded: bool = False


@router.put(
    "/check-downloaded",
    status_code=204,
    openapi_extra=form_or_json_openapi(UpdateJellyfinCheckDownloaded),
)
async def update_jellyfin_check_downloaded(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(AnyAuth(GroupEnum.admin))],
):
    _ = admin_user
    body = await model_from_request(request, UpdateJellyfinCheckDownloaded)
    jellyfin_config.set_check_downloaded(session, body.check_downloaded)
    return Response(status_code=204)


class JellyfinTestResponse(BaseModel):
    library_count: int
    triggered_scan: bool
    sample_items: list[str]


@router.get("/test-connection", response_model=JellyfinTestResponse)
async def test_jellyfin_connection(
    session: Annotated[Session, Depends(get_session)],
    client_session: Annotated[ClientSession, Depends(get_connection)],
    _: Annotated[DetailedUser, Security(AnyAuth(GroupEnum.admin))],
):
    try:
        jellyfin_config.raise_if_invalid(session)
    except JellyfinMisconfigured as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    libraries = await jellyfin_get_libraries(session, client_session)
    if not libraries:
        raise HTTPException(status_code=400, detail="Failed to connect to Jellyfin")
    logger.info("Successfully connected to Jellyfin", library_count=len(libraries))
    success = await jellyfin_trigger_scan(session, client_session)
    if not success:
        raise HTTPException(
            status_code=400, detail="Failed to trigger scan on Jellyfin"
        )
    items = await jellyfin_list_library_items(session, client_session)
    return JellyfinTestResponse(
        library_count=len(libraries),
        triggered_scan=success,
        sample_items=[item.name for item in items if item.name][:5],
    )
