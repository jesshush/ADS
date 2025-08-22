import os
from typing import List, Optional
import faiss
import numpy as np
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.config import FAISS_FOLDER
from app.core.logger import Logger
from app.models import FaissIndexMapping, UserPhotos
from app.repositories.user_repository import UserRepository

# Configure logging
logger = Logger().get_logger()


class FaissIndexMappingRepo:

    def __init__(self):
        pass

    def get_faiss_index_by_user_ids(
        self, user_ids: List[int], session: Session
    ) -> Optional[List[int]]:
        query = session.query(FaissIndexMapping.faiss_index).filter(
            FaissIndexMapping.user_id.in_(user_ids), FaissIndexMapping.status == 1
        )

        faiss_indexes = [faiss_index for (faiss_index,) in query.all()]
        return faiss_indexes if faiss_indexes else None

    def get_active_mappings(self, session: Session):
        return (
            session.query(FaissIndexMapping).filter(FaissIndexMapping.status == 1).all()
        )

    def get_active_mappings_count(self, session: Session):
        return (
            session.query(FaissIndexMapping)
            .filter(FaissIndexMapping.status == 1)
            .count()
        )

    def get_max_faiss_index(self, session: Session) -> Optional[int]:
        """Get the maximum faiss_index value from the database"""
        return session.query(func.max(FaissIndexMapping.faiss_index)).scalar()

    def get_mapping_by_faiss_index(
        self, faiss_index: int, session: Session
    ) -> FaissIndexMapping:
        return (
            session.query(FaissIndexMapping)
            .filter(
                FaissIndexMapping.faiss_index == faiss_index,
                FaissIndexMapping.status == 1,
            )
            .first()
        )

    def get_mapping_by_user_id_and_photo_id(
        self, user_id: int, user_photo_id: int, session: Session
    ) -> FaissIndexMapping:
        return (
            session.query(FaissIndexMapping)
            .filter(
                FaissIndexMapping.user_id == user_id,
                FaissIndexMapping.user_photo_id == user_photo_id,
                FaissIndexMapping.status == 1,
            )
            .first()
        )

    def create_faiss_mapping(
        self,
        faiss_index: int,
        user_id: int,
        user_photo_id: int,
        application_id: int,
        session: Session,
    ) -> FaissIndexMapping:
        mapping = FaissIndexMapping(
            faiss_index=faiss_index,
            user_id=user_id,
            user_photo_id=user_photo_id,
            application_id=application_id,
        )
        session.add(mapping)
        session.commit()
        session.refresh(mapping)
        return mapping

    def delete_mapping_by_faiss_ids(
        self, faiss_ids: List[int], session: Session
    ) -> int:
        result = (
            session.query(FaissIndexMapping)
            .filter(FaissIndexMapping.faiss_index.in_(faiss_ids))
            .update(
                {FaissIndexMapping.status: 0},
                synchronize_session=False,
            )
        )
        session.commit()
        return result


class FaissManager:

    def __init__(self, mapping_repo: FaissIndexMappingRepo, dimensions=128, nlist=100):
        """
        Initialize FAISS manager with configurable dimensions and IVF clusters.

        Args:
            mapping_repo: Repository for handling index mappings
            dimensions: Dimension of face encodings (depends on MODEL_NAME)
            nlist: Number of IVF clusters (only used when switching to IVF)
        """
        try:
            self.dimensions = dimensions
            self.nlist = nlist
            self.mapping_repo = mapping_repo
            self.current_index = 0
            self._initialize_flat_index()
        except Exception as e:
            logger.error(f"Error initializing FAISS index: {e}")
            raise

    def _initialize_flat_index(self):
        """Initialize a flat L2 index as the starting point"""
        self.index = faiss.IndexIDMap2(faiss.IndexFlatL2(self.dimensions))
        self.current_index = 0

    def _convert_to_ivf(self, session: Session):
        """Convert to IVF while handling potential gaps from deletions"""
        if self.index.ntotal < 100:
            return

        logger.info(f"Converting to IVF index with {self.nlist} clusters")

        # Get all active mappings from database (only status=1)
        active_mappings = self.mapping_repo.get_active_mappings(session)
        if not active_mappings:
            logger.warning("No active mappings found during IVF conversion")
            return

        # Get vectors for all active mappings
        vectors = []
        active_ids = []

        for mapping in active_mappings:
            try:
                # Reconstruct by ID (works even with gaps)
                vec = self.index.reconstruct(mapping.faiss_index)
                vectors.append(vec)
                active_ids.append(mapping.faiss_index)
            except Exception as e:
                logger.warning(
                    f"Couldn't reconstruct vector for ID {mapping.faiss_index}: {e}"
                )
                continue

        if not vectors:
            logger.error("No valid vectors found for conversion")
            return

        # Convert to numpy arrays
        vectors_np = np.array(vectors, dtype="float32")
        ids_np = np.array(active_ids, dtype=np.int64)

        # Create and train new IVF index
        quantizer = faiss.IndexFlatL2(self.dimensions)
        ivf_index = faiss.IndexIVFFlat(
            quantizer, self.dimensions, min(self.nlist, len(vectors_np) // 4)
        )
        new_index = faiss.IndexIDMap2(ivf_index)

        ivf_index.train(vectors_np)
        new_index.add_with_ids(vectors_np, ids_np)

        # Update references
        self.index = new_index
        logger.info(f"Converted to IVF with {self.index.ntotal} active vectors")

    def initialize(self, session: Session, user_repo: UserRepository):
        """
        Initialize index from database.

        Args:
            session: Database session
            user_repo: User repository instance
        """
        try:
            self._initialize_flat_index()

            max_id = self.mapping_repo.get_max_faiss_index(session=session)
            self.current_index = max_id + 1 if max_id is not None else 0

            # Fetch all user photos regardless of existing mappings
            user_data = user_repo.fetch_all_users(session=session)

            # Process each user photo
            for (
                user_photo_id,
                user_id,
                face_encoding_blob,
                application_id,
                existing_mapping,
            ) in user_data:
                try:
                    face_encoding = np.frombuffer(face_encoding_blob, dtype=np.float32)

                    if existing_mapping:
                        # Case 1: Existing mapping found - use the original faiss_index
                        faiss_id = existing_mapping.faiss_index
                        self.index.add_with_ids(
                            np.expand_dims(face_encoding, axis=0),
                            np.array([faiss_id]),
                        )
                    else:
                        # Case 2: No existing mapping - create new one
                        faiss_id = self.current_index
                        self.index.add_with_ids(
                            np.expand_dims(face_encoding, axis=0),
                            np.array([faiss_id]),
                        )
                        # Create new mapping in database
                        self.mapping_repo.create_faiss_mapping(
                            faiss_index=faiss_id,
                            user_id=user_id,
                            user_photo_id=user_photo_id,
                            application_id=application_id,
                            session=session,
                        )
                        self.current_index += 1

                except Exception as e:
                    logger.error(
                        f"Error processing user photo {user_photo_id} for user {user_id}: {e}"
                    )
                    continue

            logger.info(
                f"Initialized FAISS index with {self.index.ntotal} vectors. "
                f"Current ID: {self.current_index}. "
                f"Index type: {'IVFFlat' if isinstance(faiss.downcast_index(self.index.index), faiss.IndexIVFFlat) else 'FlatL2'}"
            )

        except SQLAlchemyError as e:
            logger.error(f"Database error during FAISS initialization: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error during FAISS initialization: {e}")
            raise

    def search(
        self,
        face_encoding,
        allowed_user_ids: Optional[List[int]],
        application_id: int,
        session: Session,
    ):
        try:
            allowed_ids = None
            if allowed_user_ids is not None:
                allowed_ids = self.mapping_repo.get_faiss_index_by_user_ids(
                    user_ids=allowed_user_ids, session=session
                )

            face_encoding = np.expand_dims(face_encoding, axis=0)

            # Perform search based on index type
            if isinstance(faiss.downcast_index(self.index.index), faiss.IndexIVFFlat):
                # IVF index search with ID filtering
                if allowed_ids is not None:
                    ids_np = np.array(allowed_ids, dtype=np.int64)
                    sel = faiss.IDSelectorBatch(ids_np.size, faiss.swig_ptr(ids_np))
                    params = faiss.SearchParametersIVF(sel=sel)
                    params.nprobe = int(os.getenv("NUM_OF_CLUSTERS_TO_SEARCH", 5))
                    distances, indices = self.index.search(
                        face_encoding, k=5, params=params
                    )
                else:
                    distances, indices = self.index.search(face_encoding, k=5)
            else:
                # Flat index search (brute-force)
                distances, indices = self.index.search(face_encoding, k=5)
                if allowed_ids is not None:
                    # Post-filter for allowed IDs
                    mask = np.isin(indices[0], allowed_ids)
                    indices = indices[:, mask]
                    distances = distances[:, mask]

            best_match = None
            min_distance = float("inf")
            for distance, faiss_id in zip(distances[0], indices[0]):
                if faiss_id == -1:
                    continue
                mapping = self.mapping_repo.get_mapping_by_faiss_index(
                    faiss_index=int(faiss_id), session=session
                )
                if (
                    mapping
                    and mapping.application_id == application_id
                    and distance < min_distance
                ):
                    best_match = (
                        distance,
                        mapping.user_photo_id,
                        mapping.user_id,
                        faiss_id,
                    )
                    min_distance = distance

            return best_match if best_match else (None, None, None, None)
        except Exception as e:
            logger.error(f"Error during FAISS search: {e}")
            raise

    def add_to_index(
        self, face_encoding, user_id, user_photo_id, application_id, session: Session
    ):
        try:
            faiss_id = self.current_index
            face_encoding = np.expand_dims(face_encoding, axis=0)
            self.index.add_with_ids(face_encoding, np.array([faiss_id]))
            self.mapping_repo.create_faiss_mapping(
                faiss_index=faiss_id,
                user_id=user_id,
                user_photo_id=user_photo_id,
                application_id=application_id,
                session=session,
            )
            self.current_index += 1

        except Exception as e:
            logger.error(f"Error adding face encoding to FAISS index: {e}")
            raise

    def remove_from_index(self, user_photos: UserPhotos, session: Session):
        try:
            ids_to_remove = []
            for user_photo_id, user_id in user_photos:
                mapping = self.mapping_repo.get_mapping_by_user_id_and_photo_id(
                    user_id=user_id, user_photo_id=user_photo_id, session=session
                )
                if mapping:
                    ids_to_remove.append(mapping.faiss_index)

            if ids_to_remove:
                id_selector = faiss.IDSelectorBatch(
                    np.array(ids_to_remove, dtype=np.int64)
                )
                self.index.remove_ids(id_selector)
                self.mapping_repo.delete_mapping_by_faiss_ids(
                    faiss_ids=ids_to_remove, session=session
                )

        except Exception as e:
            logger.error(f"Error removing user photos from FAISS index: {e}")
            raise

    def save_faiss_index(
        self,
        index_path=f"{FAISS_FOLDER}/faiss_index.bin",
    ):
        try:
            faiss.write_index(self.index, index_path)
            logger.info(f"Saved FAISS index to {index_path}")
        except IOError as e:
            logger.error(f"Error saving FAISS index or mapping: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error while saving FAISS index or mapping: {e}")
            raise

    def load_faiss_index(
        self,
        session: Session,
        user_repo: UserRepository,
        index_path=f"{FAISS_FOLDER}/faiss_index.bin",
    ):
        try:
            # Check if index file exists, if not, initialize from database
            if not os.path.exists(index_path):
                logger.info(
                    f"FAISS index file not found at {index_path}, initializing from database"
                )
                self.initialize(session=session, user_repo=user_repo)
                return

            # Load index and ensure proper type
            self.index = faiss.read_index(index_path)

            if not isinstance(self.index, faiss.IndexIDMap2):
                self.index = faiss.IndexIDMap2(self.index)

            # Get the maximum ID safely
            self.current_index = 0
            if self.index.ntotal > 0:
                active_mappings_count = self.mapping_repo.get_active_mappings_count(
                    session=session
                )
                if self.index.ntotal != active_mappings_count:
                    raise Exception(
                        "Database mapping count is different than index file count"
                    )

                max_id = self.mapping_repo.get_max_faiss_index(session=session)
                self.current_index = max_id + 1 if max_id is not None else 0
            else:
                # Rebuild the faiss index if file exists
                self.initialize(session=session, user_repo=user_repo)

            logger.info(
                f"Loaded FAISS index. Current index: {self.current_index}, Total vectors: {self.index.ntotal}"
            )

        except Exception as e:
            logger.error(f"Error loading FAISS index: {e}")

            # Only delete the file if it's a FAISS-related error, not a database error
            if os.path.exists(index_path):
                try:
                    os.remove(index_path)
                    logger.info(f"Deleted corrupted FAISS index file: {index_path}")
                except Exception as cleanup_error:
                    logger.error(f"Failed to delete corrupted index: {cleanup_error}")
            raise
