import json
import re
from typing import List, Optional
from fastapi import File, Form, UploadFile
from pydantic import BaseModel, ConfigDict, EmailStr, TypeAdapter, field_validator


def to_camel_case(string: str) -> str:
    parts = string.split("_")
    return parts[0] + "".join(word.capitalize() for word in parts[1:])


class DeleteUserRequest(BaseModel):
    userId: int


class DeleteUserPhotoRequest(BaseModel):
    userId: int
    userPhotoId: str


class SystemUserCreateRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    role_id: int

    model_config = ConfigDict(
        from_attributes=True, alias_generator=to_camel_case, populate_by_name=True
    )

    @field_validator("password")
    def validate_password(cls, value: str) -> str:
        if len(value) < 12:
            raise ValueError("Password must be at least 12 characters long.")
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must include at least one uppercase letter.")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must include at least one lowercase letter.")
        if not re.search(r"\d", value):
            raise ValueError("Password must include at least one digit.")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", value):
            raise ValueError("Password must include at least one special character.")
        return value


class SystemUserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class ApplicationRequest(BaseModel):
    name: str


class ServerApiKeyRequest(BaseModel):
    application_id: int


class ApplicationGroupRequest(BaseModel):
    name: str


class GroupUsersRequest(BaseModel):
    userIds: List[int]


class GroupUsersDeleteRequest(BaseModel):
    userIds: List[int]


class RecognizeFacesRequest:
    def __init__(
        self,
        groupPhoto: UploadFile = File(...),
        groupIds: Optional[str] = Form(None),
    ):
        self.group_photo = groupPhoto
        self.group_ids = self._parse_group_ids(groupIds)

    def _parse_group_ids(self, group_ids_str: Optional[str]) -> Optional[List[int]]:
        if not group_ids_str:
            return None
        try:
            return TypeAdapter(List[int]).validate_python(json.loads(group_ids_str))
        except Exception:
            raise ValueError(
                "Invalid format for groupIds. Must be a JSON array of integers."
            )
