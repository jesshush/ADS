from app.config import get_model_dimensions
from app.repositories.system_user_repository import SystemUserRepository
from app.repositories.application_group_repository import ApplicationGroupRepository
from app.repositories.application_repository import ApplicationRepository
from app.repositories.faiss_manager_repository import (
    FaissIndexMappingRepo,
    FaissManager,
)
from app.repositories.group_users_repository import GroupUsersRepository
from app.repositories.server_api_key_repository import ServerApiKeyRepository
from app.repositories.user_repository import UserRepository


# Initialize shared instances
user_repository = UserRepository()
faiss_mapping_repo = FaissIndexMappingRepo()
faiss_manager = FaissManager(faiss_mapping_repo, dimensions=get_model_dimensions())
system_user_repository = SystemUserRepository()
application_repository = ApplicationRepository()
server_api_key_repository = ServerApiKeyRepository()
application_group_repository = ApplicationGroupRepository()
group_users_repository = GroupUsersRepository()


# Dependency functions
def get_user_repository() -> UserRepository:
    return user_repository


def get_faiss_manager() -> FaissManager:
    return faiss_manager


def get_system_user_repository() -> SystemUserRepository:
    return system_user_repository


def get_application_repository() -> ApplicationRepository:
    return application_repository


def get_server_api_key_repository() -> ServerApiKeyRepository:
    return server_api_key_repository


def get_application_group_repository() -> ApplicationGroupRepository:
    return application_group_repository


def get_group_users_repository() -> GroupUsersRepository:
    return group_users_repository
