import hashlib
import secrets
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.core.logger import Logger
from app.models import ServerApiKeys

# Configure logging
logger = Logger().get_logger()


class ServerApiKeyRepository:

    def generate_api_key(self):
        raw_key = secrets.token_urlsafe(32)
        hashed_key = hashlib.sha256(raw_key.encode()).hexdigest()
        masked_key = raw_key[:4] + "..." + raw_key[-4:]
        return raw_key, hashed_key, masked_key

    def validate_api_key(self, api_key: str, session: Session) -> bool:
        hashed_api_key = hashlib.sha256(api_key.encode()).hexdigest()
        key_entry = (
            session.query(ServerApiKeys).filter_by(api_key=hashed_api_key).first()
        )
        return key_entry

    def create_api_key(self, application_id: int, session: Session):
        try:
            raw_key, hashed_key, masked_key = self.generate_api_key()
            new_key = ServerApiKeys(
                api_key=hashed_key,
                masked_api_key=masked_key,
                application_id=application_id,
            )
            session.add(new_key)
            session.commit()
            session.refresh(new_key)
            return new_key, raw_key
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error creating API key: {e}")
            raise

    def fetch_api_key_by_id(self, key_id: int, session: Session):
        try:
            return (
                session.query(ServerApiKeys)
                .filter(ServerApiKeys.id == key_id, ServerApiKeys.status == 1)
                .first()
            )
        except SQLAlchemyError as e:
            logger.error(f"Error fetching API key by ID {key_id}: {e}")
            raise

    def fetch_api_keys_by_application_id(self, application_id: int, session: Session):
        try:
            return (
                session.query(ServerApiKeys)
                .filter(
                    ServerApiKeys.application_id == application_id,
                    ServerApiKeys.status == 1,
                )
                .all()
            )
        except SQLAlchemyError as e:
            logger.error(
                f"Error fetching API keys for application ID {application_id}: {e}"
            )
            raise

    def deactivate_api_key(self, key_id: int, session: Session):
        try:
            api_key = (
                session.query(ServerApiKeys).filter(ServerApiKeys.id == key_id).first()
            )
            if api_key:
                api_key.status = 0
                session.commit()
            return api_key
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error deactivating API key {key_id}: {e}")
            raise

    def update_api_key(self, key_id: int, session: Session):
        try:
            api_key = (
                session.query(ServerApiKeys).filter(ServerApiKeys.id == key_id).first()
            )
            if api_key:
                raw_key, hashed_key, masked_key = self.generate_api_key()
                api_key.api_key = hashed_key
                api_key.masked_api_key = masked_key
                session.commit()
            return api_key, raw_key
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error updating API key {key_id}: {e}")
            raise
