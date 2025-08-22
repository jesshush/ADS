from sqlalchemy import (
    Column,
    Integer,
    LargeBinary,
    String,
    ForeignKey,
    DateTime,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.base import Base


class SystemUsers(Base):
    __tablename__ = "system_users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)
    email = Column(String(255), nullable=False, unique=True)
    password = Column(Text, nullable=False)
    role_id = Column(Integer, ForeignKey("user_roles.id"), nullable=False)
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    role = relationship("UserRoles", back_populates="system_users")
    tokens = relationship("SystemUserTokens", back_populates="system_user")


class UserRoles(Base):
    __tablename__ = "user_roles"

    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)
    description = Column(String(255), nullable=True)
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    system_users = relationship("SystemUsers", back_populates="role")


class SystemUserTokens(Base):
    __tablename__ = "system_user_tokens"

    id = Column(Integer, primary_key=True, index=True)
    system_user_id = Column(Integer, ForeignKey("system_users.id"), nullable=False)
    token = Column(Text, nullable=False, unique=True)
    created_on = Column(DateTime(timezone=True), server_default=func.now())
    expired_on = Column(DateTime(timezone=True), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    system_user = relationship("SystemUsers", back_populates="tokens")


class User(Base):
    __tablename__ = "users"
    user_id = Column("id", Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)
    application_id = Column(
        Integer, ForeignKey("applications.id"), nullable=False, index=True
    )
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    photos = relationship("UserPhotos", back_populates="user")
    application = relationship("Applications", back_populates="users")
    group_users = relationship("GroupUsers", back_populates="user")
    faiss_indices = relationship("FaissIndexMapping", back_populates="user")


class UserPhotos(Base):
    __tablename__ = "user_photos"
    id = Column("id", Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    face_encoding = Column(LargeBinary, nullable=False)
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    user = relationship("User", back_populates="photos")
    faiss_indices = relationship("FaissIndexMapping", back_populates="user_photo")


class Applications(Base):
    __tablename__ = "applications"
    id = Column("id", Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    server_api_keys = relationship("ServerApiKeys", back_populates="application")
    users = relationship("User", back_populates="application")
    application_groups = relationship("ApplicationGroups", back_populates="application")
    faiss_indices = relationship("FaissIndexMapping", back_populates="application")


class ServerApiKeys(Base):
    __tablename__ = "server_api_keys"
    id = Column("id", Integer, primary_key=True)
    api_key = Column(Text, nullable=False)
    masked_api_key = Column(Text, nullable=False)
    application_id = Column(
        Integer, ForeignKey("applications.id"), nullable=False, index=True
    )
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    application = relationship("Applications", back_populates="server_api_keys")


class ApplicationGroups(Base):
    __tablename__ = "application_groups"
    id = Column("id", Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    application_id = Column(
        Integer, ForeignKey("applications.id"), nullable=False, index=True
    )
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    application = relationship("Applications", back_populates="application_groups")
    group_users = relationship("GroupUsers", back_populates="group")


class GroupUsers(Base):
    __tablename__ = "group_users"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_group_user"),)

    id = Column("id", Integer, primary_key=True)
    group_id = Column(Integer, ForeignKey("application_groups.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    group = relationship("ApplicationGroups", back_populates="group_users")
    user = relationship("User", back_populates="group_users")


class FaissIndexMapping(Base):
    __tablename__ = "faiss_index_mapping"

    id = Column(Integer, primary_key=True, autoincrement=True)
    faiss_index = Column(Integer, unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    user_photo_id = Column(Integer, ForeignKey("user_photos.id"), nullable=False)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False)
    created_on = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    modified_on = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    status = Column(Integer, default=1, nullable=False)

    user = relationship("User", back_populates="faiss_indices")
    user_photo = relationship("UserPhotos", back_populates="faiss_indices")
    application = relationship("Applications", back_populates="faiss_indices")
