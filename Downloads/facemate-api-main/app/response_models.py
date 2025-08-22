from datetime import datetime
from typing import List
from pydantic import BaseModel, ConfigDict, EmailStr

from app.repositories.system_user_repository import RoleEnum


def to_camel_case(string: str) -> str:
    parts = string.split("_")
    return parts[0] + "".join(word.capitalize() for word in parts[1:])


class HealthCheckResponse(BaseModel):
    status: str


class RegisterFaceResponse(BaseModel):
    userId: int
    name: str
    image: str


class IdentifiedUser(BaseModel):
    userId: int
    name: str
    image: str
    originalImage: str
    score: float


class RecognizeFacesResponse(BaseModel):
    uploadedImage: str
    annotatedImage: str
    identifiedUsers: List[IdentifiedUser]
    unidentifiedUsers: List[str]


class SystemUserCreateResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: RoleEnum
    message: str


class SystemUserLoginResponse(BaseModel):
    name: str
    email: EmailStr
    role: RoleEnum
    token: str

    model_config = ConfigDict(
        from_attributes=True, alias_generator=to_camel_case, populate_by_name=True
    )


class ApplicationResponse(BaseModel):
    id: int
    name: str
    created_on: datetime

    model_config = ConfigDict(
        from_attributes=True, alias_generator=to_camel_case, populate_by_name=True
    )


class Pagination(BaseModel):
    page: int
    size: int
    total: int


class ApplicationsResponse(BaseModel):
    applications: List[ApplicationResponse]
    pagination: Pagination


class ApplicationGroupResponse(BaseModel):
    id: int
    name: str
    application_id: int
    created_on: datetime

    model_config = ConfigDict(
        from_attributes=True, alias_generator=to_camel_case, populate_by_name=True
    )


class ApplicationGroupsResponse(BaseModel):
    groups: List[ApplicationGroupResponse]
    pagination: Pagination


class ApplicationGroupDeleteResponse(BaseModel):
    success: bool
    message: str

    model_config = ConfigDict(alias_generator=to_camel_case, populate_by_name=True)


class GroupUsersResponse(BaseModel):
    added_users_count: int
    group_id: int
    application_id: int
    message: str

    model_config = ConfigDict(alias_generator=to_camel_case, populate_by_name=True)


class GroupUsersUpdateResponse(BaseModel):
    added: int
    reactivated: int
    deleted: int
    group_id: int
    application_id: int

    model_config = ConfigDict(alias_generator=to_camel_case, populate_by_name=True)


class UserResponse(BaseModel):
    user_id: int
    name: str

    model_config = ConfigDict(
        from_attributes=True, alias_generator=to_camel_case, populate_by_name=True
    )


class GroupUsersListResponse(BaseModel):
    group_id: int
    name: str
    users: List[UserResponse]
    pagination: Pagination

    model_config = ConfigDict(
        from_attributes=True, alias_generator=to_camel_case, populate_by_name=True
    )


class GroupUsersDeleteRespone(BaseModel):
    users_deleted: int
    message: str

    model_config = ConfigDict(alias_generator=to_camel_case, populate_by_name=True)
