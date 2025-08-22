from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, Query, Request, UploadFile, Form, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from io import BytesIO
from typing import Annotated, Optional
import os
import numpy as np
import cv2
import face_recognition
from PIL import Image, ImageDraw
from app.db.session import get_db
from app.config import MODEL_NAME, MODELS, USER_FOLDER, BASE_DIR, RESULTS_FOLDER
from app.dependencies import get_user_repository, get_faiss_manager
from app.repositories.faiss_manager_repository import FaissManager
from app.repositories.user_repository import UserRepository
from app.request_models import DeleteUserRequest, DeleteUserPhotoRequest
from app.response_models import RegisterFaceResponse, RecognizeFacesResponse
from app.core.logger import Logger
from app.globals import check_faiss_ready


# Dependency injection for repositories
def get_user_repo() -> UserRepository:
    return get_user_repository()


def get_faiss() -> FaissManager:
    return get_faiss_manager()


logger = Logger().get_logger()
router = APIRouter(tags=["Legacy APIs"])

THRESHOLD_DISTANCE = float(os.getenv("THRESHOLD_DISTANCE", 0.2))


def get_face_encodings_in_img_for_user(image_data: bytes, request: Request):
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


def get_face_encodings_in_img_for_recogntion(image_data: bytes, request: Request):
    if MODEL_NAME == MODELS.FACE_RECOGNITION.value:
        img = face_recognition.load_image_file(BytesIO(image_data))
        face_encodings = face_recognition.face_encodings(img)
        face_locations = face_recognition.face_locations(img)

    elif MODEL_NAME == MODELS.BUFFALO_L.value:
        np_img = np.frombuffer(image_data, np.uint8)
        img = cv2.imdecode(np_img, cv2.IMREAD_COLOR)  # returns BGR image

        # use pre-loaded model
        model = request.app.state.model
        faces = model.get(img)
        face_encodings = [face.embedding for face in faces]
        face_locations = [
            (int(bbox[1]), int(bbox[2]), int(bbox[3]), int(bbox[0]))
            for face in faces
            for bbox in [face.bbox]
        ]
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    return img, face_encodings, face_locations


def get_processed_face_encoding(face_encoding):
    if MODEL_NAME == MODELS.FACE_RECOGNITION.value:
        face_encoding = np.array(face_encoding, dtype=np.float32)

    elif MODEL_NAME == MODELS.BUFFALO_L.value:
        face_encoding = np.array(face_encoding, dtype=np.float32)
        face_encoding = face_encoding / np.linalg.norm(face_encoding)

    return face_encoding


def get_score(distance):
    if MODEL_NAME == MODELS.FACE_RECOGNITION.value:
        actual_distance = distance
    elif MODEL_NAME == MODELS.BUFFALO_L.value:
        actual_distance = distance / 2

    return float((1 - actual_distance) * 100)


# ---------------------------------------------
# DEPRECATED APIs
# ---------------------------------------------


# Register face
@router.post(
    "/register",
    response_model=RegisterFaceResponse,
    summary="Register a face in the system",
    description="This endpoint will be deprecated soon. Please use `/applications/{application_id}/register` instead.",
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
    image: UploadFile,
    name: str = Form(...),
    userId: Optional[int] = Form(None),
    user_repo: UserRepository = Depends(get_user_repo),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    # Check if FAISS index is ready
    check_faiss_ready()

    application_id = getattr(request.state, "application_id", None)
    if not application_id:
        raise HTTPException(status_code=400, detail="Missing application ID.")

    logger.debug(f"Application ID: {application_id}")

    try:
        user_id = int(userId) if userId else None
    except ValueError:
        # TO-DO : messages should come from a single file
        raise HTTPException(status_code=400, detail="userId must be a valid integer")

    image_data = await image.read()

    face_encodings = get_face_encodings_in_img_for_user(
        image_data=image_data, request=request
    )
    if len(face_encodings) == 0:
        raise HTTPException(status_code=400, detail="No face found in the image.")
    elif len(face_encodings) > 1:
        raise HTTPException(
            status_code=400,
            detail=f"{len(face_encodings)} faces found in the image. Only one face is allowed on user addition.",
        )

    face_encoding = get_processed_face_encoding(face_encoding=face_encodings[0])

    if user_id:
        existing_user = user_repo.fetch_user(user_id, application_id, db)
        if not existing_user:
            # TO-DO : messages should come from a single file
            raise HTTPException(status_code=404, detail="User ID not found.")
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
    "/images/{image_path:path}",
    summary="Retrieve an image",
    description="This endpoint will be deprecated soon. Please use `/applications/{application_id}//images/{image_path:path}` instead.",
    responses={
        200: {
            "description": "Image retrieved successfully",
            "content": {"image/jpeg": {"example": "Binary image content"}},
        },
        404: {"description": "Image not found"},
    },
)
async def get_image(image_path: str):
    """
    Retrieve an image from the server based on the provided path relative to BASE_DIR.
    """
    # Resolve the full path of the requested image
    file_path = (Path(BASE_DIR) / image_path).resolve()

    # Check if the file exists and return it
    if file_path.is_file():
        return FileResponse(file_path)
    else:
        raise HTTPException(status_code=404, detail="Image not found")


@router.delete(
    "/user",
    summary="Delete a user",
    description="This endpoint will be deprecated soon. Please use `/applications/{application_id}/user` instead.",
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
    delete_request: DeleteUserRequest,
    user_repo: UserRepository = Depends(get_user_repo),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    # Check if FAISS index is ready
    check_faiss_ready()

    application_id = getattr(request.state, "application_id", None)
    if not application_id:
        raise HTTPException(status_code=400, detail="Missing application ID.")

    user = user_repo.fetch_user(
        user_id=delete_request.userId, application_id=application_id, session=db
    )
    if not user:
        raise HTTPException(status_code=404, detail="User ID not found.")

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
    "/user-photos/{user_id}",
    summary="Retrieve user photos",
    description="This endpoint will be deprecated soon. Please use `/applications/{application_id}/user-photos/{user_id}` instead.",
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
    user_id: int,
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Number of items per page"),
    user_repo: UserRepository = Depends(get_user_repo),
):
    application_id = getattr(request.state, "application_id", None)
    if not application_id:
        raise HTTPException(status_code=400, detail="Missing application ID.")

    user = user_repo.fetch_user(
        user_id=user_id, application_id=application_id, session=db
    )
    if not user:
        raise HTTPException(status_code=404, detail="User ID not found.")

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
    "/user-photo",
    summary="Delete a specific user photo",
    description="This endpoint will be deprecated soon. Please use `/applications/{application_id}/user-photo` instead.",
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
    delete_request: DeleteUserPhotoRequest,
    user_repo: UserRepository = Depends(get_user_repo),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    """
    Delete a specific user photo based on the provided `userId` and `userPhotoId`.
    """
    # Check if FAISS index is ready
    check_faiss_ready()

    application_id = getattr(request.state, "application_id", None)
    if not application_id:
        raise HTTPException(status_code=400, detail="Missing application ID.")

    user = user_repo.fetch_user(
        user_id=delete_request.userId, application_id=application_id, session=db
    )
    if not user:
        raise HTTPException(status_code=404, detail="User ID not found.")

    try:
        parsed_application_id, photo_id, parsed_user_id = map(
            int, delete_request.userPhotoId.split("_")
        )
        if parsed_user_id != delete_request.userId:
            raise HTTPException(
                status_code=400, detail="User ID mismatch in User Photo ID."
            )
        elif parsed_application_id != application_id:
            raise HTTPException(
                status_code=400, detail="Application ID mismatch in User Photo ID."
            )
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid User Photo ID format.")

    user_photo = user_repo.fetch_user_photos_by_id(
        photo_id=photo_id,
        user_id=parsed_user_id,
        application_id=application_id,
        session=db,
    )
    if not len(user_photo):
        raise HTTPException(
            status_code=404, detail="User Photo ID not found or already deleted."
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
    "/users",
    summary="Retrieve all users",
    description="This endpoint will be deprecated soon. Please use `/applications/{application_id}/users` instead.",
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
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Number of items per page"),
    user_repo: UserRepository = Depends(get_user_repo),
):
    application_id = getattr(request.state, "application_id", None)
    if not application_id:
        raise HTTPException(status_code=400, detail="Missing application ID.")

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
        raise HTTPException(status_code=404, detail="Users not found")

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


# Recognize faces
@router.post(
    "/recognize",
    response_model=RecognizeFacesResponse,
    summary="Recognize faces in a group photo",
    description="This endpoint will be deprecated soon. Please use `/applications/{application_id}/recognize` instead.",
    responses={
        200: {
            "description": "Faces recognized successfully",
            "content": {
                "application/json": {
                    "example": {
                        "uploadedImage": "path/to/uploaded.jpg",
                        "annotatedImage": "path/to/annotated.jpg",
                        "identifiedUsers": [
                            {
                                "userId": 1,
                                "name": "John Doe",
                                "image": "path/to/identified_user_face_image.jpg",
                                "originalImage": "path/to/original_image.jpg",
                                "score": 98.5,
                            }
                        ],
                        "unidentifiedUsers": ["path/to/unidentified_1.jpg"],
                    }
                }
            },
        },
        400: {"description": "No faces found in the image"},
    },
)
async def recognize_faces(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    groupPhoto: UploadFile,
    user_repo: UserRepository = Depends(get_user_repo),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    logger.debug("Face recognition process started.")

    # Check if FAISS index is ready
    check_faiss_ready()

    application_id = getattr(request.state, "application_id", None)
    if not application_id:
        raise HTTPException(status_code=400, detail="Missing application ID.")

    current_folder = str(uuid.uuid4())
    result_subfolder = os.path.join(RESULTS_FOLDER, current_folder)
    identified_folder = os.path.join(result_subfolder, "identified")
    unidentified_folder = os.path.join(result_subfolder, "unidentified")
    os.makedirs(identified_folder, exist_ok=True)
    os.makedirs(unidentified_folder, exist_ok=True)

    group_photo = groupPhoto
    image_data = await group_photo.read()

    # get face encodings
    img, face_encodings, face_locations = get_face_encodings_in_img_for_recogntion(
        image_data=image_data, request=request
    )
    if len(face_encodings) == 0:
        # TO-DO : messages should come from a single file
        raise HTTPException(
            status_code=400, detail="No faces found in the group photo."
        )

    pil_image = Image.fromarray(img)
    draw = ImageDraw.Draw(pil_image)

    results = {
        "uploadedImage": "",
        "annotatedImage": "",
        "identifiedUsers": [],
        "unidentifiedUsers": [],
    }

    identified_users = {}
    unidentified_users = {}

    for i, face_encoding in enumerate(face_encodings):
        # prepare encoding as per model
        face_encoding = get_processed_face_encoding(face_encoding=face_encoding)
        distance, user_photo_id, user_id, index_of_best_match = faiss_manager.search(
            face_encoding=face_encoding,
            allowed_user_ids=None,
            application_id=application_id,
            session=db,
        )
        top, right, bottom, left = face_locations[i]
        face_image = pil_image.crop((left, top, right, bottom))

        if (
            user_id
            and index_of_best_match < faiss_manager.current_index
            and distance < THRESHOLD_DISTANCE
        ):
            user_data = user_repo.fetch_user(user_id, application_id, db)

            if user_data:
                if user_id in identified_users:
                    # Check if the new face has a less distance
                    if distance < identified_users[user_id]["distance"]:
                        # Move the previously identified face to the unidentified list
                        prev_face = identified_users[user_id]
                        unidentified_users[prev_face["index"]] = {
                            "index": prev_face["index"],
                            "image": f"unidentified_{prev_face['index']}.jpg",
                            "annotations": prev_face["annotations"],
                            "locations": prev_face["locations"],
                        }

                        # Replace with the new face
                        face_filename = (
                            f"{application_id}_{user_photo_id}_{user_id}.jpg"
                        )
                        face_path = os.path.join(identified_folder, face_filename)

                        identified_users[user_id] = {
                            "index": i,
                            "distance": distance,
                            "image": face_filename,
                            "userId": user_data.user_id,
                            "name": user_data.name,
                            "score": float((1 - distance) * 100),
                            "annotations": face_image,
                            "locations": [left, top, right, bottom],
                        }
                    else:
                        # Add to unidentified list
                        unidentified_users[i] = {
                            "index": i,
                            "image": f"unidentified_{i}.jpg",
                            "annotations": face_image,
                            "locations": [left, top, right, bottom],
                        }
                else:
                    # Add a new identified face
                    face_filename = f"{application_id}_{user_photo_id}_{user_id}.jpg"
                    identified_users[user_id] = {
                        "index": i,
                        "distance": distance,
                        "image": face_filename,
                        "userId": user_data.user_id,
                        "name": user_data.name,
                        "score": float((1 - distance) * 100),
                        "annotations": face_image,
                        "locations": [left, top, right, bottom],
                    }
            else:
                # Add to unidentified list
                unidentified_users[i] = {
                    "index": i,
                    "image": f"unidentified_{i}.jpg",
                    "annotations": face_image,
                    "locations": [left, top, right, bottom],
                }
        else:
            # Add to unidentified list
            unidentified_users[i] = {
                "index": i,
                "image": f"unidentified_{i}.jpg",
                "annotations": face_image,
                "locations": [left, top, right, bottom],
            }

    # Add identified users to results
    for data in identified_users.values():
        face_path = os.path.join(identified_folder, data["image"])
        original_image_path = os.path.join(USER_FOLDER, data["image"])
        data["annotations"].save(face_path)
        results["identifiedUsers"].append(
            {
                "userId": data["userId"],
                "name": data["name"],
                "image": face_path.split("/", 1)[1],
                "originalImage": original_image_path.split("/", 1)[1],
                "score": data["score"],
            }
        )

        left, top, right, bottom = data["locations"]
        draw.rectangle([left, top, right, bottom], outline="green", width=3)
        draw.text(
            (left, top - 10), f"{data["name"]}: {data["score"]:.2f}", fill="green"
        )

    # Add unidentified users to results
    for data in unidentified_users.values():
        face_path = os.path.join(unidentified_folder, data["image"])
        data["annotations"].save(face_path)
        results["unidentifiedUsers"].append(face_path.split("/", 1)[1])

        left, top, right, bottom = data["locations"]
        draw.rectangle([left, top, right, bottom], outline="red", width=3)
        draw.text((left, top - 10), f"Unidentified: {data["index"]}", fill="red")

    # Save annotated image
    annotated_image_path = os.path.join(
        result_subfolder, f"{current_folder}_annotated.jpg"
    )
    pil_image.save(annotated_image_path)
    results["annotatedImage"] = annotated_image_path.split("/", 1)[1]

    # Save uploaded image
    uploaded_image_path = os.path.join(
        result_subfolder, f"{current_folder}_uploaded.jpg"
    )
    with open(uploaded_image_path, "wb") as f:
        f.write(image_data)
    results["uploadedImage"] = uploaded_image_path.split("/", 1)[1]

    logger.debug("Face recognition completed successfully.")
    return results
