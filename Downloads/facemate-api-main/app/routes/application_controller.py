from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from typing import Annotated
from app.repositories.application_repository import ApplicationRepository
from app.db.session import get_db
from app.dependencies import get_application_repository
from app.request_models import ApplicationRequest
from app.response_models import ApplicationResponse, ApplicationsResponse, Pagination
from app.constants.error_messages import ErrorMessages


def get_application_repo() -> ApplicationRepository:
    return get_application_repository()


router = APIRouter(tags=["Application"])


@router.post(
    "/applications",
    response_model=ApplicationResponse,
    summary="Register an application",
)
async def create_application(
    db: Annotated[Session, Depends(get_db)],
    request: ApplicationRequest,
    application_repo: ApplicationRepository = Depends(get_application_repo),
) -> ApplicationResponse:
    existing_application = application_repo.fetch_application_by_name(request.name, db)
    if existing_application:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.ALREADY_EXISTS
        )
    application = application_repo.create_application(
        application_name=request.name, session=db
    )
    return application


@router.get(
    "/applications/{application_id}",
    response_model=ApplicationResponse,
    summary="Fetch application by ID",
)
async def get_application(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    application_repo: ApplicationRepository = Depends(get_application_repo),
) -> ApplicationResponse:
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    application = application_repo.fetch_application_by_id(
        applcation_id=application_id, session=db
    )
    if not application:
        raise HTTPException(status_code=404, detail=ErrorMessages.Application.NOT_FOUND)

    return application


@router.get(
    "/applications",
    response_model=ApplicationsResponse,
    summary="Fetch all applications",
)
async def get_applications(
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Number of items per page"),
    application_repo: ApplicationRepository = Depends(get_application_repo),
) -> ApplicationsResponse:

    # Calculate offset and limit for pagination
    offset = (page - 1) * size
    limit = size

    # Fetch total number of applications
    total_applications = application_repo.count_applications(session=db)

    applications = application_repo.fetch_all_applications(
        offset=offset, limit=limit, session=db
    )
    if not applications:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.Application.NO_APPLICATIONS
        )

    return ApplicationsResponse(
        applications=applications,
        pagination=Pagination(
            page=page,
            size=size,
            total=total_applications,
        ),
    )
