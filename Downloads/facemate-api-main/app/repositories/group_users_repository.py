from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import SQLAlchemyError
from typing import List
from app.core.logger import Logger
from app.models import GroupUsers

# Configure logging
logger = Logger().get_logger()


class GroupUsersRepository:

    def add_users_in_group(
        self, user_ids: List[int], application_group_id: int, session: Session
    ):
        try:
            for user_id in user_ids:
                group_user = GroupUsers(group_id=application_group_id, user_id=user_id)
                session.add(group_user)
            session.commit()
            return len(user_ids)
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error in adding users to group {application_group_id}: {e}")
            raise

    def update_users_in_group(
        self, new_user_ids: List[int], application_group_id: int, session: Session
    ):
        try:
            # Fetch all current group users
            current_users = (
                session.query(GroupUsers)
                .filter(GroupUsers.group_id == application_group_id)
                .all()
            )

            current_user_ids = {gu.user_id for gu in current_users if gu.status == 1}
            new_user_ids_set = set(new_user_ids)

            # Users to add
            users_to_add = new_user_ids_set - current_user_ids

            # Users to reactivate (status was 0 before)
            users_to_reactivate = [
                gu
                for gu in current_users
                if gu.user_id in users_to_add and gu.status == 0
            ]

            # Users to delete
            users_to_remove = [
                gu
                for gu in current_users
                if gu.user_id not in new_user_ids_set and gu.status == 1
            ]

            add_count = 0
            reactivate_count = 0
            delete_count = 0

            # Reactivate soft-deleted users
            for user in users_to_reactivate:
                user.status = 1
                reactivate_count += 1

            # Add new users
            for user_id in users_to_add:
                if not any(gu.user_id == user_id for gu in users_to_reactivate):
                    session.add(
                        GroupUsers(group_id=application_group_id, user_id=user_id)
                    )
                    add_count += 1

            # Soft delete users no longer in group
            for user in users_to_remove:
                user.status = 0
                delete_count += 1

            session.commit()
            return {
                "added": add_count,
                "reactivated": reactivate_count,
                "deleted": delete_count,
            }
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error updating users for group {application_group_id}: {e}")
            raise

    def count_users_in_group(self, application_group_id: int, session: Session):
        try:
            return (
                session.query(GroupUsers)
                .filter(
                    GroupUsers.group_id == application_group_id, GroupUsers.status == 1
                )
                .count()
            )
        except SQLAlchemyError as e:
            logger.error(f"Error counting users in group {application_group_id}: {e}")
            raise

    def fetch_users_in_group(
        self, application_group_id: int, offset: int, limit: int, session: Session
    ):
        try:
            users_in_group = (
                session.query(GroupUsers)
                .options(joinedload(GroupUsers.user))
                .filter(
                    GroupUsers.group_id == application_group_id, GroupUsers.status == 1
                )
                .offset(offset)
                .limit(limit)
                .all()
            )
            return users_in_group
        except SQLAlchemyError as e:
            logger.error(f"Error fetching users in group {application_group_id}: {e}")
            raise

    def delete_users_from_group(
        self, application_group_id: int, user_ids: List[int], session: Session
    ):
        try:
            result = (
                session.query(GroupUsers)
                .filter(
                    GroupUsers.group_id == application_group_id,
                    GroupUsers.user_id.in_(user_ids),
                    GroupUsers.status == 1,
                )
                .update(
                    {GroupUsers.status: 0},
                    synchronize_session=False,
                )
            )
            session.commit()
            return result  # Number of records updated
        except SQLAlchemyError as e:
            logger.error(f"Error deleting users from group {application_group_id}: {e}")
            session.rollback()
            raise
