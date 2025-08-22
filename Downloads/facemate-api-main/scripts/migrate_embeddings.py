from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
import os
import cv2
import numpy as np
import face_recognition
from insightface.app import FaceAnalysis

from app.dependencies import get_faiss_manager, get_user_repository
from app.config import MODEL_NAME, MODELS, USER_FOLDER
from app.models import FaissIndexMapping, User, UserPhotos


load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_original_image_path(application_id: int, photo_id: int, user_id: int) -> str:
    """
    Returns the path to the original image file for a given user photo.
    """
    base_image_directory = USER_FOLDER
    image_filename = f"{application_id}_{photo_id}_{user_id}.jpg"
    image_path = os.path.join(base_image_directory, image_filename)
    return image_path


def initialise_model():
    if MODEL_NAME == MODELS.FACE_RECOGNITION.value:
        # no init needed
        return None
    elif MODEL_NAME == MODELS.BUFFALO_L.value:
        # Initialize InsightFace model once
        print("Initializing InsightFace model (this may take a moment)...")
        model = FaceAnalysis(name="buffalo_l")
        model.prepare(ctx_id=-1, det_size=(640, 640))
        return model


def get_face_encodings_in_img(img, model=None):
    if MODEL_NAME == MODELS.FACE_RECOGNITION.value:
        # Convert BGR (cv2) to RGB for face_recognition
        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        face_encodings = face_recognition.face_encodings(rgb_img)

    elif MODEL_NAME == MODELS.BUFFALO_L.value and model is not None:
        # use pre-loaded model
        faces = model.get(img)
        face_encodings = [face.embedding for face in faces]

    return face_encodings


def get_processed_face_encoding(face_encodings):
    if MODEL_NAME == MODELS.FACE_RECOGNITION.value:
        face_encoding = np.array(face_encodings[0], dtype=np.float32)

    elif MODEL_NAME == MODELS.BUFFALO_L.value:
        face_encoding = np.array(face_encodings[0], dtype=np.float32)
        face_encoding = face_encoding / np.linalg.norm(face_encoding)

    return face_encoding


def migrate_embeddings_to_insightface():
    """
    Migrates all face_recognition embeddings in the database to InsightFace embeddings and vice versa
    by re-encoding from original images and updating the 'face_encoding' column in-place.
    Photos that cannot be re-encoded will have their status set to 0 (inactive).
    """

    db = SessionLocal()
    print(f"Starting embedding migration to {MODEL_NAME}...")

    try:
        # Initialise the required model
        model = initialise_model()
        print(f"Model {MODEL_NAME} is initialised for recognition.")

        # Query all active user photos (status=1)
        all_user_photos = (
            db.query(UserPhotos)
            .join(User, User.user_id == UserPhotos.user_id)
            .filter(UserPhotos.status == 1)
            .all()
        )
        total_photos = len(all_user_photos)
        processed_count = 0
        migrated_count = 0
        deactivated_count = 0

        print(f"Found {total_photos} active user photos to process.")

        for photo_record in all_user_photos:
            processed_count += 1
            application_id = photo_record.user.application_id
            user_id = photo_record.user_id
            photo_id = photo_record.id

            original_image_path = get_original_image_path(
                application_id=application_id, photo_id=photo_id, user_id=user_id
            )

            # Find the corresponding FAISS mapping record
            faiss_mapping_record = (
                db.query(FaissIndexMapping)
                .filter(
                    FaissIndexMapping.user_photo_id == photo_id,
                    FaissIndexMapping.status == 1,
                )
                .first()
            )

            if not os.path.exists(original_image_path):
                print(
                    f"[{processed_count}/{total_photos}] Deactivating user {user_id}, photo {photo_id}, application {application_id}: Original image not found at '{original_image_path}'."
                )
                photo_record.status = 0  # Mark photo as inactive
                if faiss_mapping_record:
                    faiss_mapping_record.status = 0  # Mark FAISS mapping as inactive
                deactivated_count += 1
                db.add(photo_record)
                if faiss_mapping_record:
                    db.add(faiss_mapping_record)
                continue

            img = cv2.imread(original_image_path)
            if img is None:
                print(
                    f"[{processed_count}/{total_photos}] Deactivating user {user_id}, photo {photo_id}: Could not load image from '{original_image_path}' (corrupted?)."
                )
                photo_record.status = 0  # Mark photo as inactive
                if faiss_mapping_record:
                    faiss_mapping_record.status = 0  # Mark FAISS mapping as inactive
                deactivated_count += 1
                db.add(photo_record)
                if faiss_mapping_record:
                    db.add(faiss_mapping_record)
                continue

            try:
                # Get model embeddings
                face_encodings = get_face_encodings_in_img(img=img, model=model)

                if len(face_encodings) == 0 or len(face_encodings) > 1:
                    print(
                        f"[{processed_count}/{total_photos}] Deactivating user {user_id}, photo {photo_id}, application {application_id}: {len(face_encodings)} face detected in '{original_image_path}'."
                    )
                    photo_record.status = 0  # Mark photo as inactive
                    if faiss_mapping_record:
                        faiss_mapping_record.status = (
                            0  # Mark FAISS mapping as inactive
                        )
                    deactivated_count += 1
                    db.add(photo_record)
                    if faiss_mapping_record:
                        db.add(faiss_mapping_record)
                    continue

                # use the detected face's embedding
                face_encoding = get_processed_face_encoding(
                    face_encodings=face_encodings
                )

                # Update the face_encoding in-place
                photo_record.face_encoding = face_encoding.tobytes()
                # photo_record.status remains 1 (active) if successfully re-encoded
                db.add(photo_record)  # Mark for update

                migrated_count += 1

                # Commit in batches
                if processed_count % 100 == 0:  # Commit every 100 photos
                    db.commit()
                    print(
                        f"[{processed_count}/{total_photos}] Committed {migrated_count} embeddings and {deactivated_count} deactivations so far..."
                    )
                else:
                    print(f"[{processed_count}/{total_photos}] Completed.")

            except Exception as e:
                db.rollback()  # Rollback changes for the current batch if an error occurs
                print(
                    f"[{processed_count}/{total_photos}] ERROR processing user {user_id}, photo {photo_id}, application {application_id} from '{original_image_path}': {e}. Rolling back current transaction and deactivating photo."
                )
                photo_record.status = (
                    0  # Mark photo as inactive due to processing error
                )
                if faiss_mapping_record:
                    faiss_mapping_record.status = 0  # Mark FAISS mapping as inactive
                deactivated_count += 1
                db.add(photo_record)
                if faiss_mapping_record:
                    db.add(faiss_mapping_record)
                # Re-commit this single record's status change if rollback affected it
                db.commit()  # Commit the status change immediately after rollback

        # Final commit for any remaining records
        db.commit()
        print("\n--- Migration Summary ---")
        print(f"Total photos processed: {processed_count}")
        print(f"Successfully migrated (re-encoded): {migrated_count}")
        print(f"Deactivated (image/face issues): {deactivated_count}")
        print(
            "Migration complete. Remember to rebuild your FAISS index by querying only ACTIVE records!"
        )

    except Exception as e:
        print(
            f"\nAN UNHANDLED CRITICAL ERROR OCCURRED DURING MIGRATION: {e}. Rolling back all changes."
        )
        db.rollback()  # Ensure full rollback on unhandled exceptions
    finally:
        db.close()


def rebuild_faiss_index():
    print("Starting rebuilding Faiss Index file...")
    faiss_manager = get_faiss_manager()
    user_repository = get_user_repository()

    db = SessionLocal()
    try:
        faiss_manager.initialize(session=db, user_repo=user_repository)
        faiss_manager.save_faiss_index()
        print("Rebuilding Faiss Index complete.")
    except Exception as e:
        print(f"Error in rebuiling faiss index: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    # Run the migration
    migrate_embeddings_to_insightface()

    # Rebuild the faiss index
    rebuild_faiss_index()
