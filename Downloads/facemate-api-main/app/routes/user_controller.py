from pathlib import Path
from fastapi import APIRouter, Depends, Query, Request, UploadFile, Form, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from io import BytesIO
from typing import Annotated, Optional
import os
import numpy as np
import cv2
import face_recognition
from app.db.session import get_db
from app.config import MODEL_NAME, MODELS, USER_FOLDER, BASE_DIR
from app.dependencies import get_user_repository, get_faiss_manager
from app.repositories.faiss_manager_repository import FaissManager
from app.repositories.user_repository import UserRepository
from app.request_models import DeleteUserRequest, DeleteUserPhotoRequest
from app.response_models import RegisterFaceResponse
from app.constants.error_messages import ErrorMessages
from app.globals import check_faiss_ready

router = APIRouter(tags=["User"])


# Dependency injection for repositories
def get_user_repo() -> UserRepository:
    return get_user_repository()


def get_faiss() -> FaissManager:
    return get_faiss_manager()


def get_face_encodings_in_img(image_data: bytes, request: Request):
    if MODEL_NAME == MODELS.FACE_RECOGNITION.value:
        img = face_recognition.load_image_file(BytesIO(image_data))
        face_encodings = face_recognition.face_encodings(img)

    elif MODEL_NAME == MODELS.BUFFALO_L.value:
        np_img = np.frombuffer(image_data, np.uint8)
        img = cv2.imdecode(np_img, cv2.IMREAD_COLOR)  # returns BGR image

        # use pre-loaded model
        model = request.app.state.model
        faces = model.get(img)
        face_encodings = [face.embedding for face in faces]

    return face_encodings


def get_processed_face_encoding(face_encoding):
    if MODEL_NAME == MODELS.FACE_RECOGNITION.value:
        face_encoding = np.array(face_encoding, dtype=np.float32)

    elif MODEL_NAME == MODELS.BUFFALO_L.value:
        face_encoding = np.array(face_encoding, dtype=np.float32)
        face_encoding = face_encoding / np.linalg.norm(face_encoding)

    return face_encoding


# Register face
@router.post(
    "/applications/{application_id}/register",
    response_model=RegisterFaceResponse,
    summary="Register a face in the system",
    description="Uploads an image containing a single face, extracts its encoding, and registers it to the database.",
    responses={
        200: {
            "description": "Face registered successfully",
            "content": {
                "application/json": {
                    "example": {
                        "userId": 1,
                        "name": "John Doe",
                        "image": "path/to/image.jpg",
                    }
                }
            },
        },
        400: {"description": "Invalid image (no face found)"},
        404: {"description": "Invalid User ID"},
    },
)
async def register_face(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    image: UploadFile,
    name: str = Form(...),
    userId: Optional[int] = Form(None),
    user_repo: UserRepository = Depends(get_user_repo),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    # Check if FAISS index is ready
    check_faiss_ready()

    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    try:
        user_id = int(userId) if userId else None
    except ValueError:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.User.INVALID_USER_ID_FORMAT
        )

    image_data = await image.read()

    face_encodings = get_face_encodings_in_img(image_data=image_data, request=request)
    if len(face_encodings) == 0:
        raise HTTPException(status_code=400, detail=ErrorMessages.User.NO_FACE)
    elif len(face_encodings) > 1:
        raise HTTPException(
            status_code=400,
            detail=ErrorMessages.User.MORE_THAN_ONE_FACE,
        )

    face_encoding = get_processed_face_encoding(face_encoding=face_encodings[0])

    if user_id:
        existing_user = user_repo.fetch_user(user_id, application_id, db)
        if not existing_user:
            raise HTTPException(status_code=404, detail=ErrorMessages.User.NOT_FOUND)
        else:
            user_photo_id = user_repo.insert_user_photo(
                user_id, face_encoding.tobytes(), db
            )
    else:
        user_id = user_repo.insert_user(name, application_id, db)
        user_photo_id = user_repo.insert_user_photo(
            user_id, face_encoding.tobytes(), db
        )

    faiss_manager.add_to_index(
        face_encoding=face_encoding,
        user_id=user_id,
        user_photo_id=user_photo_id,
        application_id=application_id,
        session=db,
    )

    image_filename = f"{application_id}_{user_photo_id}_{user_id}.jpg"
    image_path = os.path.join(USER_FOLDER, image_filename)
    with open(image_path, "wb") as f:
        f.write(image_data)

    return {"userId": user_id, "name": name, "image": image_path.split("/", 1)[1]}


@router.get(
    "/applications/{application_id}/images/{image_path:path}",
    summary="Retrieve an image",
    description="Fetches an image stored on the server using its relative path. The image is returned as a binary file.",
    responses={
        200: {
            "description": "Image retrieved successfully",
            "content": {"image/jpeg": {"example": "Binary image content"}},
        },
        404: {"description": "Image not found"},
    },
)
async def get_image(request: Request, application_id: int, image_path: str):
    """
    Retrieve an image from the server based on the provided path relative to BASE_DIR.
    """
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    # Resolve the full path of the requested image
    file_path = (Path(BASE_DIR) / image_path).resolve()

    # Check if the file exists and return it
    if file_path.is_file():
        return FileResponse(file_path)
    else:
        raise HTTPException(status_code=404, detail=ErrorMessages.User.FILE_NOT_FOUND)


@router.delete(
    "/applications/{application_id}/user",
    summary="Delete a user",
    description=(
        "Deletes a user based on the provided `userId`. The deletion process includes:"
        "\n- Soft deletion of the user and associated photos in the database."
        "\n- Removing associated photos from the FAISS index."
    ),
    responses={
        200: {
            "description": "User deleted successfully",
            "content": {
                "application/json": {
                    "example": {
                        "message": "User has been deleted successfully",
                        "deletedUser": {
                            "userId": 1,
                            "name": "John Doe",
                        },
                        "deletedPhotos": 3,
                    }
                }
            },
        },
        404: {"description": "User ID not found."},
        422: {"description": "Validation error."},
    },
)
async def delete_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    delete_request: DeleteUserRequest,
    user_repo: UserRepository = Depends(get_user_repo),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    # Check if FAISS index is ready
    check_faiss_ready()

    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    user = user_repo.fetch_user(
        user_id=delete_request.userId, application_id=application_id, session=db
    )
    if not user:
        raise HTTPException(status_code=404, detail=ErrorMessages.User.NOT_FOUND)

    # Fetch all user photos
    user_photos = user_repo.fetch_user_photos(
        user_id=delete_request.userId, application_id=application_id, session=db
    )

    # Soft delete the user
    user, user_photos_deleted = user_repo.delete_user(user=user, session=db)

    # Remove associated photos from FAISS index
    faiss_manager.remove_from_index(user_photos=user_photos, session=db)

    return {
        "message": "User has been deleted successfully",
        "deletedUser": {
            "userId": user.user_id,
            "name": user.name,
        },
        "deletedPhotos": user_photos_deleted,
    }


@router.get(
    "/applications/{application_id}/user-photos/{user_id}",
    summary="Retrieve user photos",
    description=(
        "Fetches all photos associated with a specific user based on their `user_id`. "
        "Returns the user's details along with a paginated list of relative paths to their photos."
    ),
    responses={
        200: {
            "description": "User photos retrieved successfully",
            "content": {
                "application/json": {
                    "example": {
                        "user": {
                            "userId": 1,
                            "name": "John Doe",
                        },
                        "userPhotos": [
                            "user_photos/1_101_1.jpg",
                            "user_photos/1_102_1.jpg",
                        ],
                        "pagination": {
                            "page": 1,
                            "size": 10,
                            "total": 42,
                        },
                    }
                }
            },
        },
        404: {"description": "User ID not found."},
        422: {"description": "Validation error."},
    },
)
async def get_user_photos(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    user_id: int,
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Number of items per page"),
    user_repo: UserRepository = Depends(get_user_repo),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    user = user_repo.fetch_user(
        user_id=user_id, application_id=application_id, session=db
    )
    if not user:
        raise HTTPException(status_code=404, detail=ErrorMessages.User.NOT_FOUND)

    # Calculate offset and limit for pagination
    offset = (page - 1) * size
    limit = size

    # Fetch total number of photos for the user
    total_photos = user_repo.count_user_photos(
        user_id=user_id, application_id=application_id, session=db
    )

    # Fetch paginated photos
    user_photos = user_repo.fetch_user_photos_paginated(
        user_id=user_id,
        application_id=application_id,
        offset=offset,
        limit=limit,
        session=db,
    )

    result = [
        os.path.join(USER_FOLDER, f"{application_id}_{photo_id}_{user_id}.jpg").split(
            "/", 1
        )[1]
        for photo_id, user_id in user_photos
    ]

    return {
        "user": {"userId": user_id, "name": user.name},
        "userPhotos": result,
        "pagination": {
            "page": page,
            "size": size,
            "total": total_photos,
        },
    }


@router.delete(
    "/applications/{application_id}/user-photo",
    summary="Delete a specific user photo",
    description=(
        "Deletes a specific photo associated with a user based on the provided `userId` and `userPhotoId`."
        "\nThe deletion process includes:"
        "\n- Validating the user and photo ID."
        "\n- Removing the photo from the database and FAISS index."
    ),
    responses={
        200: {
            "description": "User photo deleted successfully",
            "content": {
                "application/json": {
                    "example": {
                        "message": "User Photo 1_123_1 has been deleted successfully.",
                        "deletedUser": {
                            "userId": 1,
                            "name": "John Doe",
                        },
                        "deletedPhotos": 1,
                    }
                }
            },
        },
        400: {
            "description": "Invalid input or User ID mismatch in User Photo ID.",
        },
        404: {
            "description": "User or User Photo ID not found or already deleted.",
        },
        422: {
            "description": "Validation error.",
        },
    },
)
async def delete_user_photo(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    delete_request: DeleteUserPhotoRequest,
    user_repo: UserRepository = Depends(get_user_repo),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    """
    Delete a specific user photo based on the provided `userId` and `userPhotoId`.
    """
    # Check if FAISS index is ready
    check_faiss_ready()

    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    user = user_repo.fetch_user(
        user_id=delete_request.userId, application_id=application_id, session=db
    )
    if not user:
        raise HTTPException(status_code=404, detail=ErrorMessages.User.NOT_FOUND)

    try:
        parsed_application_id, photo_id, parsed_user_id = map(
            int, delete_request.userPhotoId.split("_")
        )
        if parsed_user_id != delete_request.userId:
            raise HTTPException(
                status_code=400, detail=ErrorMessages.User.USER_ID_MISMATCH
            )
        elif parsed_application_id != application_id:
            raise HTTPException(
                status_code=400, detail=ErrorMessages.User.APPLICATION_ID_MISMATCH
            )
    except ValueError:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.User.INVALID_USER_PHOTO_ID_FORMAT
        )

    user_photo = user_repo.fetch_user_photos_by_id(
        photo_id=photo_id,
        user_id=parsed_user_id,
        application_id=application_id,
        session=db,
    )
    if not len(user_photo):
        raise HTTPException(
            status_code=404, detail=ErrorMessages.User.USER_PHOTO_NOT_FOUND
        )

    user_photos_deleted = user_repo.delete_user_photo(
        user_id=parsed_user_id,
        photo_id=photo_id,
        session=db,
    )

    # Remove associated photos from FAISS index
    faiss_manager.remove_from_index(user_photos=user_photo, session=db)

    return {
        "message": f"User Photo {delete_request.userPhotoId} has been deleted successfully.",
        "deletedUser": {
            "userId": user.user_id,
            "name": user.name,
        },
        "deletedPhotos": user_photos_deleted,
    }


@router.get(
    "/applications/{application_id}/users",
    summary="Retrieve all users",
    description="Returns the list of all users in the application.",
    responses={
        200: {
            "description": "Users retrieved successfully",
            "content": {
                "application/json": {
                    "example": {
                        "users": [
                            {
                                "userId": 1,
                                "name": "John Doe",
                                "createdOn": "2025-04-01T12:34:56",
                                "applicationId": 1001,
                                "userPhotos": [
                                    "user_photos/1001_101_1.jpg",
                                    "user_photos/1001_102_1.jpg",
                                ],
                            },
                            {
                                "userId": 2,
                                "name": "Jane Smith",
                                "createdOn": "2025-04-02T09:12:00",
                                "applicationId": 1001,
                                "userPhotos": [],
                            },
                        ],
                        "pagination": {
                            "page": 1,
                            "size": 10,
                            "total": 42,
                        },
                    }
                }
            },
        },
        404: {"description": "Users not found."},
        422: {"description": "Validation error."},
    },
)
async def get_all_users(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    application_id: int,
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Number of items per page"),
    user_repo: UserRepository = Depends(get_user_repo),
):
    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    # Calculate offset and limit for pagination
    offset = (page - 1) * size
    limit = size

    # Fetch total number of users for the given application
    total_users = user_repo.count_users_in_application(
        application_id=application_id, session=db
    )

    # Fetch paginated users
    users = user_repo.fetch_all_users_in_application_paginated(
        application_id=application_id,
        offset=offset,
        limit=limit,
        session=db,
    )

    if not users:
        raise HTTPException(status_code=404, detail=ErrorMessages.User.NO_USERS)

    result = []
    for user in users:
        result.append(
            {
                "userId": user.user_id,
                "name": user.name,
                "createdOn": user.created_on,
                "applicationId": user.application_id,
                "userPhotos": [
                    os.path.join(
                        USER_FOLDER,
                        f"{application_id}_{user_photo.id}_{user_photo.user_id}.jpg",
                    ).split("/", 1)[1]
                    for user_photo in user.photos
                ],
            }
        )

    return {
        "users": result,
        "pagination": {
            "page": page,
            "size": size,
            "total": total_users,
        },
    }
