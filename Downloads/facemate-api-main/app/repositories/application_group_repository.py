from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.core.logger import Logger
from app.models import ApplicationGroups
from app.request_models import ApplicationGroupRequest

# Configure logging
logger = Logger().get_logger()


class ApplicationGroupRepository:

    def create_application_group(
        self, group_name: str, application_id: int, session: Session
    ):
        try:
            application_group = ApplicationGroups(
                name=group_name, application_id=application_id
            )
            session.add(application_group)
            session.commit()
            return application_group
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error creating the application group: {e}")
            raise

    def count_groups_in_application(self, application_id: int, session: Session):
        try:
            return (
                session.query(ApplicationGroups)
                .filter(
                    ApplicationGroups.application_id == application_id,
                    ApplicationGroups.status == 1,
                )
                .count()
            )
        except SQLAlchemyError as e:
            logger.error(f"Error counting groups in application {application_id}: {e}")
            raise

    def fetch_groups_in_application(
        self, application_id: int, offset: int, limit: int, session: Session
    ):
        try:
            application_groups = (
                session.query(ApplicationGroups)
                .filter(
                    ApplicationGroups.application_id == application_id,
                    ApplicationGroups.status == 1,
                )
                .offset(offset)
                .limit(limit)
                .all()
            )
            return application_groups
        except SQLAlchemyError as e:
            logger.error(f"Error fetching application groups: {e}")
            raise

    def fetch_application_group_by_id(
        self, application_group_id: int, application_id: int, session: Session
    ):
        try:
            application_group = (
                session.query(ApplicationGroups)
                .filter(
                    ApplicationGroups.id == application_group_id,
                    ApplicationGroups.application_id == application_id,
                    ApplicationGroups.status == 1,
                )
                .first()
            )
            return application_group
        except SQLAlchemyError as e:
            logger.error(
                f"Error fetching application group with id {application_group_id}: {e}"
            )
            raise

    def update_application_group(
        self,
        application_group: ApplicationGroups,
        group_data: ApplicationGroupRequest,
        session: Session,
    ):
        try:
            # Dynamically update only provided fields
            for field, value in group_data.model_dump(exclude_unset=True).items():
                setattr(application_group, field, value)

            session.commit()
            return application_group
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error updating application group: {e}")
            raise

    def delete_application_group(
        self, application_group: ApplicationGroups, session: Session
    ):
        try:
            application_group.status = 0
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error deleting application group: {e}")
            raise
