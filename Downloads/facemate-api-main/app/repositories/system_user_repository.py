from enum import Enum
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from typing import Optional
from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta, timezone
from app.models import SystemUserTokens, SystemUsers, UserRoles
from app.config import SECRET_KEY, ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM
from app.core.logger import Logger

# Configure logging
logger = Logger().get_logger()

# Global instance for CryptContext
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class RoleEnum(str, Enum):
    ADMIN = "admin"


class SystemUserRepository:

    def hash_password(self, password: str) -> str:
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    def mark_token_inactive(
        self, system_user_id: int, token: str, session: Session
    ) -> bool:
        try:
            token_entry = (
                session.query(SystemUserTokens)
                .filter_by(system_user_id=system_user_id, token=token, status=1)
                .first()
            )
            if not token_entry:
                return False

            token_entry.status = 0
            token_entry.expired_on = datetime.now(timezone.utc)
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(
                f"Error in marking token inactive for system user (id = {system_user_id}): {e}"
            )
            raise

    def create_jwt_token(self, data: dict, session: Session) -> str:
        to_encode = data.copy()
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        )
        to_encode.update({"exp": expire})
        token = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

        # save to db
        try:
            token_entry = SystemUserTokens(
                system_user_id=data["system_user_id"], token=token, expired_on=expire
            )
            session.add(token_entry)
            session.commit()
            return token
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(
                f"Error in saving token to database for system user (id = {data["system_user_id"]}): {e}"
            )
            raise

    def get_role(self, role_id: int, session: Session) -> UserRoles:
        try:
            role = session.query(UserRoles).filter(UserRoles.id == role_id).first()
            return role
        except SQLAlchemyError as e:
            logger.error(f"Error fetching user role for id {role_id}: {e}")
            raise

    def get_by_email(self, email: str, session: Session) -> Optional[SystemUsers]:
        try:
            return (
                session.query(SystemUsers)
                .filter(SystemUsers.email == email and SystemUsers.status == 1)
                .first()
            )
        except SQLAlchemyError as e:
            logger.error(f"Error fetching system user for email {email}: {e}")
            raise

    def create_system_user(
        self, name: str, email: str, password: str, role_id: int, session: Session
    ) -> SystemUsers:
        try:
            hashed_password = self.hash_password(password)
            system_user = SystemUsers(
                name=name, email=email, password=hashed_password, role_id=role_id
            )
            session.add(system_user)
            session.commit()
            session.refresh(system_user)
            return system_user
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error creating system user ({name, email}): {e}")
            raise
