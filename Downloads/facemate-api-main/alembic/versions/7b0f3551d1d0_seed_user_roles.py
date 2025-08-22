"""seed_user_roles

Revision ID: 7b0f3551d1d0
Revises: b4b91006ea61
Create Date: 2025-06-11 22:37:54.504142

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7b0f3551d1d0'
down_revision: Union[str, None] = 'b4b91006ea61'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Seed roles
    op.execute(
        sa.text(
            """
            INSERT INTO user_roles (id, name, description, status)
            VALUES 
                (1, 'admin', 'Administrator role', 1),
                (2, 'app-user', 'Application user role', 1)
            """
        )
    )


def downgrade() -> None:
    op.execute("DELETE FROM user_roles WHERE id IN (1, 2)")
