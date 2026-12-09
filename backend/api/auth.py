import secrets

from fastapi import APIRouter, HTTPException, Request, Response

from api.schemas.auth import (
    OperatorLoginRequest,
    OperatorLoginResponse,
    OperatorSessionResponse,
)
from config import Settings

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/login",
    response_model=OperatorLoginResponse,
    summary="Create a short-lived operator session",
)
def login(
    payload: OperatorLoginRequest,
    request: Request,
) -> OperatorLoginResponse:
    settings: Settings = request.app.state.settings
    configured = settings.sentinel_access_key
    if configured is None:
        raise HTTPException(status_code=503, detail="Operator access is unavailable.")
    if not secrets.compare_digest(
        payload.access_key.get_secret_value(),
        configured.get_secret_value(),
    ):
        raise HTTPException(status_code=401, detail="Invalid access key.")

    session_id, record = request.app.state.session_store.create()
    return OperatorLoginResponse(
        session_id=session_id,
        expires_at=record.expires_at,
    )


@router.get(
    "/session",
    response_model=OperatorSessionResponse,
    summary="Check the active operator session",
)
def session(request: Request) -> OperatorSessionResponse:
    settings: Settings = request.app.state.settings
    record = getattr(request.state, "operator_session", None)
    return OperatorSessionResponse(
        auth_mode=settings.api_auth_mode,
        expires_at=record.expires_at if record is not None else None,
    )


@router.post(
    "/logout",
    status_code=204,
    summary="Revoke the active operator session",
)
def logout(request: Request) -> Response:
    session_id = getattr(request.state, "operator_session_id", None)
    request.app.state.session_store.revoke(session_id)
    return Response(status_code=204)
