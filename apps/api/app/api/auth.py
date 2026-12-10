"""Single-user account setup and login endpoints."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, SessionDep
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.schemas.auth import AccountSetup, LoginRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["authentication"])
_LOCAL_USER_ID = str(UUID("00000000-0000-0000-0000-000000000001"))


def _set_session(response: Response, user_id: str) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.auth_cookie_name,
        create_access_token(user_id),
        max_age=settings.auth_token_hours * 3600,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )


@router.get("/status")
async def setup_status(session: SessionDep) -> dict[str, bool]:
    count = await session.scalar(select(func.count()).select_from(User))
    return {"setup_required": not bool(count)}


@router.post("/setup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def setup_account(payload: AccountSetup, response: Response, session: SessionDep) -> User:
    count = await session.scalar(select(func.count()).select_from(User))
    if count:
        raise HTTPException(status.HTTP_409_CONFLICT, "This local workspace is already set up.")
    user = User(
        id=_LOCAL_USER_ID,
        username=payload.username,
        password_hash=hash_password(payload.password),
        active=True,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This local workspace is already set up.") from exc
    await session.refresh(user)
    _set_session(response, user.id)
    return user


@router.post("/login", response_model=UserResponse)
async def login(payload: LoginRequest, response: Response, session: SessionDep) -> User:
    user = await session.scalar(select(User).where(User.username == payload.username))
    if user is None or not user.active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "The username or password is incorrect.")
    _set_session(response, user.id)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> Response:
    settings = get_settings()
    response.delete_cookie(settings.auth_cookie_name, httponly=True, samesite="lax", path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserResponse)
async def who_am_i(user: CurrentUser) -> User:
    return user
