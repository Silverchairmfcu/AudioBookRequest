from typing import Annotated

from aiohttp import ClientSession
from fastapi import APIRouter, Depends, Form, Response, Security
from sqlmodel import Session

from app.internal.auth.authentication import ABRAuth, DetailedUser
from app.internal.jellyfin.config import jellyfin_config
from app.internal.models import GroupEnum
from app.routers.api.settings.jellyfin import (
    read_jellyfin as api_read_jellyfin,
)
from app.util.connection import get_connection
from app.util.db import get_session
from app.util.templates import catalog_response

router = APIRouter(prefix="/jellyfin")


@router.get("")
async def read_jellyfin(
    session: Annotated[Session, Depends(get_session)],
    client_session: Annotated[ClientSession, Depends(get_connection)],
    admin_user: Annotated[DetailedUser, Security(ABRAuth(GroupEnum.admin))],
):
    response = await api_read_jellyfin(
        session=session,
        client_session=client_session,
        admin_user=admin_user,
    )
    return catalog_response(
        "Settings.Jellyfin",
        user=admin_user,
        jellyfin_base_url=response.jellyfin_base_url,
        jellyfin_api_key=response.jellyfin_api_key,
        jellyfin_library_ids=response.jellyfin_library_ids,
        jellyfin_check_downloaded=response.jellyfin_check_downloaded,
        jellyfin_libraries=response.jellyfin_libraries,
    )


@router.put("/hx-base-url")
def update_jellyfin_base_url(
    base_url: Annotated[str, Form()],
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(ABRAuth(GroupEnum.admin))],
):
    _ = admin_user
    jellyfin_config.set_base_url(session, base_url)
    return Response(status_code=204, headers={"HX-Refresh": "true"})


@router.put("/hx-api-key")
def update_jellyfin_api_key(
    api_key: Annotated[str, Form(alias="api_token")],
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(ABRAuth(GroupEnum.admin))],
):
    _ = admin_user
    jellyfin_config.set_api_key(session, api_key)
    return Response(status_code=204, headers={"HX-Refresh": "true"})


@router.put("/hx-libraries")
def update_jellyfin_libraries(
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(ABRAuth(GroupEnum.admin))],
    library_ids: Annotated[list[str] | None, Form()] = None,
):
    _ = admin_user
    jellyfin_config.set_library_ids(session, library_ids or [])
    return Response(status_code=204, headers={"HX-Refresh": "true"})


@router.put("/hx-check-downloaded")
def update_jellyfin_check_downloaded(
    session: Annotated[Session, Depends(get_session)],
    admin_user: Annotated[DetailedUser, Security(ABRAuth(GroupEnum.admin))],
    check_downloaded: Annotated[bool, Form()] = False,
):
    _ = admin_user
    jellyfin_config.set_check_downloaded(session, check_downloaded)
    return Response(status_code=204, headers={"HX-Refresh": "true"})
