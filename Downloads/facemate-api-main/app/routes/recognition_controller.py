import uuid
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from io import BytesIO
from typing import Annotated
import os
from dotenv import load_dotenv
from PIL import Image, ImageDraw
import numpy as np
import cv2
import face_recognition
from app.db.session import get_db
from app.config import MODEL_NAME, MODELS, RESULTS_FOLDER, USER_FOLDER
from app.dependencies import (
    get_application_group_repository,
    get_user_repository,
    get_faiss_manager,
)
from app.repositories.application_group_repository import ApplicationGroupRepository
from app.repositories.faiss_manager_repository import FaissManager
from app.repositories.user_repository import UserRepository
from app.request_models import RecognizeFacesRequest
from app.response_models import RecognizeFacesResponse
from app.core.logger import Logger
from app.constants.error_messages import ErrorMessages
from app.globals import check_faiss_ready

load_dotenv()

logger = Logger().get_logger()
router = APIRouter(tags=["Recognition"])

THRESHOLD_DISTANCE = float(os.getenv("THRESHOLD_DISTANCE", 0.2))


# Dependency injection for repositories
def get_user_repo() -> UserRepository:
    return get_user_repository()


def get_application_group_repo() -> ApplicationGroupRepository:
    return get_application_group_repository()


def get_faiss() -> FaissManager:
    return get_faiss_manager()


def get_face_encodings_in_img(image_data: bytes, request: Request):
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


# Recognize faces
@router.post(
    "/applications/{application_id}/recognize",
    response_model=RecognizeFacesResponse,
    summary="Recognize faces in a group photo",
    description="Identifies registered users in a group photo and returns details of identified and unidentified faces.",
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
    application_id: int,
    form_data: RecognizeFacesRequest = Depends(),
    user_repo: UserRepository = Depends(get_user_repo),
    application_group_repo: ApplicationGroupRepository = Depends(
        get_application_group_repo
    ),
    faiss_manager: FaissManager = Depends(get_faiss),
):
    logger.debug("Face recognition process started.")

    # Check if FAISS index is ready
    check_faiss_ready()

    parsed_application_id = getattr(request.state, "application_id", None)
    if application_id != parsed_application_id:
        raise HTTPException(
            status_code=400, detail=ErrorMessages.Application.INVALID_ID
        )

    logger.debug(f"Application ID: {application_id}")

    group_ids = form_data.group_ids
    if group_ids:
        logger.debug(f"Received group IDs: {group_ids}")
        for group_id in group_ids:
            existing_application_group = (
                application_group_repo.fetch_application_group_by_id(
                    application_group_id=group_id,
                    application_id=application_id,
                    session=db,
                )
            )
            if not existing_application_group:
                logger.error(
                    f"Group ID {group_id} not found in application {application_id}."
                )
                raise HTTPException(
                    status_code=404,
                    detail=f"Group ID {group_id}: {ErrorMessages.ApplicationGroup.NOT_FOUND}",
                )

    current_folder = str(uuid.uuid4())
    result_subfolder = os.path.join(RESULTS_FOLDER, current_folder)
    identified_folder = os.path.join(result_subfolder, "identified")
    unidentified_folder = os.path.join(result_subfolder, "unidentified")
    os.makedirs(identified_folder, exist_ok=True)
    os.makedirs(unidentified_folder, exist_ok=True)

    group_photo = form_data.group_photo
    image_data = await group_photo.read()

    # get face encodings
    img, face_encodings, face_locations = get_face_encodings_in_img(
        image_data=image_data, request=request
    )
    if len(face_encodings) == 0:
        raise HTTPException(status_code=400, detail=ErrorMessages.User.NO_FACE)

    pil_image = Image.fromarray(img)
    draw = ImageDraw.Draw(pil_image)

    results = {
        "uploadedImage": "",
        "annotatedImage": "",
        "identifiedUsers": [],
        "unidentifiedUsers": [],
    }

    allowed_user_ids = user_repo.fetch_user_ids_in_groups_and_application(
        group_ids=group_ids, application_id=application_id, session=db
    )
    logger.debug(f"Allowed user IDs for matching: {allowed_user_ids}")

    identified_users = {}
    unidentified_users = {}

    for i, face_encoding in enumerate(face_encodings):
        # prepare encoding as per model
        face_encoding = get_processed_face_encoding(face_encoding=face_encoding)
        distance, user_photo_id, user_id, index_of_best_match = faiss_manager.search(
            face_encoding=face_encoding,
            allowed_user_ids=allowed_user_ids,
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
                            "score": get_score(distance),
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
                        "score": get_score(distance),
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
