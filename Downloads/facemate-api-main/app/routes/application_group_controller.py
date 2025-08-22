from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from typing import Annotated
from app.db.session import get_db
from app.dependencies import (
    get_application_repository,
    get_application_group_repository,
    get_group_users_repository,
)
from app.repositories.application_group_repository import ApplicationGroupRepository
from app.repositories.application_repository import ApplicationRepository
from app.repositories.group_users_repository import GroupUsersRepository
from app.request_models import (
    ApplicationGroupRequest,
    GroupUsersRequest,
    GroupUsersDeleteRequest,
)
from app.response_models import (
    ApplicationGroupDeleteResponse,
    ApplicationGroupResponse,
    ApplicationGroupsResponse,
    Pagination,
    GroupUsersListResponse,
    GroupUsersResponse,
    GroupUsersUpdateResponse,
    GroupUsersDeleteRespone,
    UserResponse,
    Pagination,
)
from app.constants.error_messages import ErrorMessages


def get_application_repo() -> ApplicationRepository:
    return get_application_repository()


def get_application_group_repo() -> ApplicationGroupRepository:
    return get_application_group_repository()


def get_group_users_repo() -> GroupUsersRepository:
    return get_group_users_repository()


router = APIRouter(tags=["Application Groups"])


@router.post(
    "/applications/{application_id}/groups",
    response_model=ApplicationGroupResponse,
    summary="Register an application group",
)
async def create_application_group(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    group_request: ApplicationGroupRequest,
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    application_group = application_group_repo.create_application_group(
        group_name=group_request.name, application_id=application_id, session=db
    )
    return application_group


@router.get(
    "/applications/{application_id}/groups",
    response_model=ApplicationGroupsResponse,
    summary="Retrieves all groups in an application",
)
async def get_groups_in_application(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Number of groups per page"),
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    # Calculate offset and limit for pagination
    offset = (page - 1) * size
    limit = size

    # Fetch total number of groups for the given application
    total_groups = application_group_repo.count_groups_in_application(
        application_id=application_id, session=db
    )

    # Fetch paginated groups
    groups = application_group_repo.fetch_groups_in_application(
        application_id=application_id, offset=offset, limit=limit, session=db
    )

    if not groups:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.ApplicationGroup.NO_GROUPS
        )

    return ApplicationGroupsResponse(
        groups=groups,
        pagination=Pagination(
            page=page,
            size=size,
            total=total_groups,
        ),
    )


@router.put(
    "/applications/{application_id}/groups/{group_id}",
    response_model=ApplicationGroupResponse,
    summary="Update an application group",
)
async def update_application_group(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    group_id: int,
    group_request: ApplicationGroupRequest,
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    existing_application_group = application_group_repo.fetch_application_group_by_id(
        application_group_id=group_id, application_id=application_id, session=db
    )
    if not existing_application_group:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.ApplicationGroup.NOT_FOUND
        )

    # Update group details
    application_group = application_group_repo.update_application_group(
        application_group=existing_application_group,
        group_data=group_request,
        session=db,
    )
    return application_group


@router.delete(
    "/applications/{application_id}/groups/{group_id}",
    response_model=ApplicationGroupDeleteResponse,
    summary="Delete an application group",
)
async def delete_application_group(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    group_id: int,
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    existing_application_group = application_group_repo.fetch_application_group_by_id(
        application_group_id=group_id, application_id=application_id, session=db
    )
    if not existing_application_group:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.ApplicationGroup.NOT_FOUND
        )

    # Delete the group
    success = application_group_repo.delete_application_group(
        application_group=existing_application_group, session=db
    )
    return ApplicationGroupDeleteResponse(
        success=success,
        message=("Application group deleted successfully."),
    )


@router.post(
    "/applications/{application_id}/groups/{group_id}/users",
    response_model=GroupUsersResponse,
    summary="Add users in an application group",
)
async def add_users_in_group(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    group_id: int,
    group_users_request: GroupUsersRequest,
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
    group_users_repo: GroupUsersRepository = Depends(get_group_users_repo),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    existing_application_group = application_group_repo.fetch_application_group_by_id(
        application_group_id=group_id, application_id=application_id, session=db
    )
    if not existing_application_group:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.ApplicationGroup.NOT_FOUND
        )

    # Add users to group
    unique_user_ids = list(set(group_users_request.userIds))
    added_users_count = group_users_repo.add_users_in_group(
        user_ids=unique_user_ids, application_group_id=group_id, session=db
    )

    return GroupUsersResponse(
        added_users_count=added_users_count,
        group_id=group_id,
        application_id=application_id,
        message=f"{added_users_count} user(s) added to group successfully.",
    )


@router.put(
    "/applications/{application_id}/groups/{group_id}/users",
    response_model=GroupUsersUpdateResponse,
    summary="Update users in an application group",
)
async def update_users_in_group(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    group_id: int,
    group_users_request: GroupUsersRequest,
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
    group_users_repo: GroupUsersRepository = Depends(get_group_users_repo),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    existing_application_group = application_group_repo.fetch_application_group_by_id(
        application_group_id=group_id, application_id=application_id, session=db
    )
    if not existing_application_group:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.ApplicationGroup.NOT_FOUND
        )

    unique_user_ids = list(set(group_users_request.userIds))

    result = group_users_repo.update_users_in_group(
        new_user_ids=unique_user_ids,
        application_group_id=group_id,
        session=db,
    )

    return GroupUsersUpdateResponse(
        added=result["added"],
        reactivated=result["reactivated"],
        deleted=result["deleted"],
        group_id=group_id,
        application_id=application_id,
    )


@router.get(
    "/applications/{application_id}/groups/{group_id}/users",
    response_model=GroupUsersListResponse,
    summary="Retrieves users in an application group",
)
async def get_users_in_group(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    group_id: int,
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Number of users per page"),
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
    group_users_repo: GroupUsersRepository = Depends(get_group_users_repo),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    existing_application_group = application_group_repo.fetch_application_group_by_id(
        application_group_id=group_id, application_id=application_id, session=db
    )
    if not existing_application_group:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.ApplicationGroup.NOT_FOUND
        )

    # Calculate offset and limit for pagination
    offset = (page - 1) * size
    limit = size

    # Fetch total number of groups for the given application
    total_users_in_group = group_users_repo.count_users_in_group(
        application_group_id=group_id, session=db
    )

    # Fetch paginated groups
    users_in_group = group_users_repo.fetch_users_in_group(
        application_group_id=group_id, offset=offset, limit=limit, session=db
    )

    if not users_in_group:
        raise HTTPException(
            status_code=404,
            detail=f"{ErrorMessages.ApplicationGroup.NO_USERS}: {group_id}",
        )

    users = [
        UserResponse(user_id=gu.user.user_id, name=gu.user.name)
        for gu in users_in_group
    ]

    return GroupUsersListResponse(
        group_id=group_id,
        name=existing_application_group.name,
        users=users,
        pagination=Pagination(
            page=page,
            size=size,
            total=total_users_in_group,
        ),
    )


@router.delete(
    "/applications/{application_id}/groups/{group_id}/users",
    response_model=GroupUsersDeleteRespone,
    summary="Deletes users from an application group",
)
async def delete_users_in_group(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    group_id: int,
    delete_request: GroupUsersDeleteRequest,
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
    group_users_repo: GroupUsersRepository = Depends(get_group_users_repo),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    existing_group = application_group_repo.fetch_application_group_by_id(
        application_group_id=group_id,
        application_id=application_id,
        session=db,
    )
    if not existing_group:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.ApplicationGroup.NOT_FOUND
        )

    deleted_count = group_users_repo.delete_users_from_group(
        application_group_id=group_id, user_ids=delete_request.userIds, session=db
    )
    if deleted_count == 0:
        raise HTTPException(
            status_code=404, detail=ErrorMessages.ApplicationGroup.NO_USERS_TO_DELETE
        )

    return GroupUsersDeleteRespone(
        users_deleted=deleted_count,
        message=f"{deleted_count} user(s) removed from the group.",
    )
