from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.core.logger import Logger
from app.models import Applications

# Configure logging
logger = Logger().get_logger()


class ApplicationRepository:

    def create_application(self, application_name: str, session: Session):
        try:
            application = Applications(name=application_name)
            session.add(application)
            session.commit()
            return application
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error creating the application: {e}")
            raise

    def fetch_application_by_id(self, applcation_id: int, session: Session):
        try:
            application = (
                session.query(Applications)
                .filter(Applications.id == applcation_id, Applications.status == 1)
                .first()
            )
            return application
        except SQLAlchemyError as e:
            logger.error(f"Error fetching application with id {applcation_id}: {e}")
            raise

    def fetch_application_by_name(self, application_name: str, session: Session):
        try:
            application = (
                session.query(Applications)
                .filter(Applications.name == application_name, Applications.status == 1)
                .first()
            )
            return application
        except SQLAlchemyError as e:
            logger.error(f"Error fetching {application_name} application: {e}")
            raise

    def fetch_all_applications(self, offset: int, limit: int, session: Session):
        try:
            applications = session.query(Applications).offset(offset).limit(limit).all()
            return applications
        except SQLAlchemyError as e:
            logger.error(f"Error fetching applications: {e}")
            raise

    def count_applications(self, session: Session):
        try:
            return session.query(Applications).filter(Applications.status == 1).count()
        except SQLAlchemyError as e:
            logger.error(f"Error counting applications: {e}")
            raise
