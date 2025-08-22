from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Annotated
from app.db.session import get_db
from app.dependencies import get_application_repository, get_server_api_key_repository
from app.repositories.application_repository import ApplicationRepository
from app.repositories.server_api_key_repository import ServerApiKeyRepository
from app.request_models import ServerApiKeyRequest
from app.constants.error_messages import ErrorMessages


def get_application_repo() -> ApplicationRepository:
    return get_application_repository()


def get_server_api_key_repo() -> ServerApiKeyRepository:
    return get_server_api_key_repository()


router = APIRouter(tags=["Server Api Key"])


@router.post("/server-api-keys/generate")
async def generate_server_api_key(
    db: Annotated[Session, Depends(get_db)],
    request: ServerApiKeyRequest,
    application_repo: ApplicationRepository = Depends(get_application_repo),
    server_repo: ServerApiKeyRepository = Depends(get_server_api_key_repo),
):
    application = application_repo.fetch_application_by_id(
        applcation_id=request.application_id, session=db
    )
    if not application:
        raise HTTPException(status_code=404, detail=ErrorMessages.Application.NOT_FOUND)
    new_key, raw_key = server_repo.create_api_key(
        application_id=request.application_id, session=db
    )
    return {"apiKey": raw_key}
