from fastapi import APIRouter, Depends, HTTPException, Request
from app.repositories.faiss_manager_repository import FaissManager
from app.repositories.user_repository import UserRepository
from sqlalchemy.orm import Session
from typing import Annotated
from app.repositories.system_user_repository import SystemUserRepository
from app.db.session import get_db
from app.dependencies import (
    get_faiss_manager,
    get_system_user_repository,
    get_user_repository,
)
from app.request_models import SystemUserCreateRequest, SystemUserLoginRequest
from app.response_models import SystemUserCreateResponse, SystemUserLoginResponse
from app.constants.error_messages import ErrorMessages
from app.globals import check_faiss_ready


def get_system_user_repo() -> SystemUserRepository:
    return get_system_user_repository()


def get_user_repo() -> UserRepository:
    return get_user_repository()


def get_faiss() -> FaissManager:
    return get_faiss_manager()


router = APIRouter(tags=["Admin"])


@router.post(
    "/system-users",
    response_model=SystemUserCreateResponse,
    summary="Creates a system user",
)
def create_system_user(
    db: Annotated[Session, Depends(get_db)],
    request: SystemUserCreateRequest,
    system_user_repo: SystemUserRepository = Depends(get_system_user_repo),
) -> SystemUserCreateResponse:
    existing_user = system_user_repo.get_by_email(email=request.email, session=db)
    if existing_user:
        raise HTTPException(
            status_code=409, detail=ErrorMessages.Admin.USER_ALREADY_EXISTS
        )

    existing_role = system_user_repo.get_role(role_id=request.role_id, session=db)
    if not existing_role:
        raise HTTPException(status_code=404, detail=ErrorMessages.Admin.ROLE_NOT_FOUND)

    system_user = system_user_repo.create_system_user(
        name=request.name,
        email=request.email,
        password=request.password,
        role_id=request.role_id,
        session=db,
    )
    return SystemUserCreateResponse(
        id=system_user.id,
        name=system_user.name,
        email=system_user.email,
        role=system_user.role.name,
        message="System User created successfully",
    )


@router.post(
    "/login",
    response_model=SystemUserLoginResponse,
    summary="System User Login API",
)
def system_user_login(
    db: Annotated[Session, Depends(get_db)],
    request: SystemUserLoginRequest,
    system_user_repo: SystemUserRepository = Depends(get_system_user_repo),
) -> SystemUserLoginResponse:
    system_user = system_user_repo.get_by_email(email=request.email, session=db)

    if not system_user:
        raise HTTPException(status_code=404, detail=ErrorMessages.Admin.USER_NOT_FOUND)

    if not system_user_repo.verify_password(request.password, system_user.password):
        raise HTTPException(
            status_code=401, detail=ErrorMessages.Auth.INVALID_CREDENTIALS
        )

    token_data = {
        "email": system_user.email,
        "system_user_id": system_user.id,
        "role": system_user.role.name,
    }
    jwt_token = system_user_repo.create_jwt_token(token_data, session=db)

    return SystemUserLoginResponse(
        name=system_user.name,
        email=system_user.email,
        role=system_user.role.name,
        token=jwt_token,
    )


@router.post("/logout")
def system_user_logout(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    system_user_repo: SystemUserRepository = Depends(get_system_user_repo),
) -> dict:
    # Get bearer token from Authorization header
    auth_header = request.headers.get("authorization")
    if not auth_header or not auth_header.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail=ErrorMessages.Auth.MISSING_TOKEN)

    token = auth_header.split(" ", 1)[1].strip()

    # Extract user info from JWT payload (set in middleware)
    jwt_payload = request.state.jwt_payload
    system_user_id = jwt_payload.get("system_user_id")

    if not system_user_id:
        raise HTTPException(status_code=400, detail=ErrorMessages.Auth.INVALID_PAYLOAD)

    # Mark token as inactive in DB
    success = system_user_repo.mark_token_inactive(
        system_user_id=system_user_id, token=token, session=db
    )

    if not success:
        raise HTTPException(
            status_code=404,
            detail=ErrorMessages.Auth.TOKEN_NOT_FOUND,
        )

    return {"message": "Logged out successfully"}


@router.post("/reload-faiss")
def reload_faiss_index(
    db: Annotated[Session, Depends(get_db)],
    user_repo: UserRepository = Depends(get_user_repo),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    # Check if FAISS index is ready
    check_faiss_ready()

    try:
        faiss_manager.load_faiss_index(session=db, user_repo=user_repo)
        return {"status": "success", "message": "FAISS index reloaded from disk"}
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"{ErrorMessages.Admin.FAISS_RELOAD_FAILED}: {str(e)}",
        )
