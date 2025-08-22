from typing import List, Optional
from sqlalchemy import and_, select
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import SQLAlchemyError
from app.core.logger import Logger
from app.models import FaissIndexMapping, GroupUsers, User, UserPhotos

# Configure logging
logger = Logger().get_logger()


class UserRepository:

    def fetch_all_users(self, session: Session):
        try:
            result = session.execute(
                select(
                    UserPhotos.id,
                    UserPhotos.user_id,
                    UserPhotos.face_encoding,
                    User.application_id,
                    FaissIndexMapping,
                )
                .join(User, User.user_id == UserPhotos.user_id)
                .join(
                    FaissIndexMapping,
                    and_(
                        FaissIndexMapping.user_photo_id == UserPhotos.id,
                        FaissIndexMapping.status == 1,
                    ),
                    isouter=True,
                )
                .filter(
                    User.status == 1,
                    UserPhotos.status == 1,
                )
            )
            return result.all()
        except SQLAlchemyError as e:
            logger.error(f"Error fetching all users: {e}")
            raise

    def fetch_all_users_in_application_paginated(
        self,
        application_id: int,
        offset: int,
        limit: int,
        session: Session,
    ):
        try:
            result = (
                session.query(User)
                .options(joinedload(User.photos))
                .filter(
                    User.status == 1,
                    User.application_id == application_id,
                    User.photos.any(UserPhotos.status == 1),
                )
                .offset(offset)
                .limit(limit)
            )
            return result.all()
        except SQLAlchemyError as e:
            logger.error(
                f"Error fetching list of users for application {application_id}: {e}"
            )
            raise

    def count_users_in_application(self, application_id: int, session: Session):
        try:
            return (
                session.query(User)
                .filter(User.application_id == application_id, User.status == 1)
                .count()
            )
        except SQLAlchemyError as e:
            logger.error(f"Error counting users in application {application_id}: {e}")
            raise

    def fetch_user(self, user_id: int, application_id: int, session: Session):
        try:
            user = (
                session.query(User)
                .filter(
                    User.user_id == user_id,
                    User.application_id == application_id,
                    User.status == 1,
                )
                .first()
            )
            return user
        except SQLAlchemyError as e:
            logger.error(f"Error fetching user {user_id}: {e}")
            raise

    def fetch_user_photos_by_id(
        self, photo_id: int, user_id: int, application_id: int, session: Session
    ):
        try:
            result = (
                session.query(UserPhotos.id, UserPhotos.user_id)
                .join(User, User.user_id == UserPhotos.user_id)
                .filter(
                    User.application_id == application_id,
                    UserPhotos.id == photo_id,
                    UserPhotos.user_id == user_id,
                    UserPhotos.status == 1,
                )
            )
            return result.all()
        except SQLAlchemyError as e:
            logger.error(f"Error fetching photo {photo_id} for user {user_id}: {e}")
            raise

    def fetch_user_photos(self, user_id: int, application_id: int, session: Session):
        try:
            result = (
                session.query(UserPhotos.id, UserPhotos.user_id)
                .join(User, User.user_id == UserPhotos.user_id)
                .filter(
                    User.application_id == application_id,
                    UserPhotos.user_id == user_id,
                    UserPhotos.status == 1,
                )
            )
            return result.all()
        except SQLAlchemyError as e:
            logger.error(f"Error fetching photos for user {user_id}: {e}")
            raise

    def fetch_user_photos_paginated(
        self,
        user_id: int,
        application_id: int,
        offset: int,
        limit: int,
        session: Session,
    ):
        try:
            result = (
                session.query(UserPhotos.id, UserPhotos.user_id)
                .join(User, User.user_id == UserPhotos.user_id)
                .filter(
                    User.application_id == application_id,
                    UserPhotos.user_id == user_id,
                    UserPhotos.status == 1,
                )
                .offset(offset)
                .limit(limit)
            )
            return result.all()
        except SQLAlchemyError as e:
            logger.error(f"Error fetching paginated photos for user {user_id}: {e}")
            raise

    def count_user_photos(self, user_id: int, application_id: int, session: Session):
        try:
            return (
                session.query(UserPhotos)
                .join(User, User.user_id == UserPhotos.user_id)
                .filter(
                    User.application_id == application_id,
                    UserPhotos.user_id == user_id,
                    UserPhotos.status == 1,
                )
                .count()
            )
        except SQLAlchemyError as e:
            logger.error(f"Error counting photos for user {user_id}: {e}")
            raise

    def insert_user(self, name: str, application_id: int, session: Session):
        try:
            user = User(name=name, application_id=application_id)
            session.add(user)
            session.commit()
            return user.user_id
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error inserting user {name}: {e}")
            raise

    def insert_user_photo(self, user_id: int, face_encoding: bytes, session: Session):
        try:
            user_photo = UserPhotos(user_id=user_id, face_encoding=face_encoding)
            session.add(user_photo)
            session.commit()
            return user_photo.id
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error inserting photo for user {user_id}: {e}")
            raise

    def delete_user(self, user: User, session: Session):
        try:
            rows_updated = self.delete_user_photos(
                user_id=user.user_id,
                session=session,
            )
            user.status = 0
            session.commit()
            return user, rows_updated
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error deleting user {user.user_id}: {e}")
            raise

    def delete_user_photos(self, user_id: int, session: Session):
        try:
            rows_updated = (
                session.query(UserPhotos)
                .filter(
                    UserPhotos.user_id == user_id,
                    UserPhotos.status == 1,
                )
                .update({"status": 0}, synchronize_session="fetch")
            )
            session.commit()
            return rows_updated
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error deleting photos for user {user_id}: {e}")
            raise

    def delete_user_photo(self, user_id: int, photo_id: int, session: Session):
        try:
            rows_updated = (
                session.query(UserPhotos)
                .filter(
                    UserPhotos.id == photo_id,
                    UserPhotos.user_id == user_id,
                    UserPhotos.status == 1,
                )
                .update({"status": 0}, synchronize_session="fetch")
            )
            session.commit()
            return rows_updated
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error deleting photo {photo_id} for user {user_id}: {e}")
            raise

    def fetch_user_ids_in_groups_and_application(
        self, group_ids: Optional[List[int]], application_id: int, session: Session
    ) -> Optional[List[int]]:
        try:
            query = session.query(User.user_id).filter(
                User.application_id == application_id, User.status == 1
            )

            if group_ids:
                query = query.join(GroupUsers).filter(
                    GroupUsers.group_id.in_(group_ids), GroupUsers.status == 1
                )

            user_ids = [user_id for (user_id,) in query.distinct()]
            return user_ids if user_ids else None

        except SQLAlchemyError as e:
            logger.error(f"Error fetching user_ids from application and groups: {e}")
            raise
