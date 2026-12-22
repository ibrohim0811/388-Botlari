"""empty message

Revision ID: 7e345801a9db
Revises: 3b889a60c9bc
Create Date: 2026-12-22 16:11:17.255079

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7e345801a9db'
down_revision: Union[str, Sequence[str], None] = '3b889a60c9bc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Avval nullable qilib qo'shamiz
    op.add_column("users", sa.Column("username", sa.String(length=255), nullable=True))

    # 2. Eski userlarga unikal vaqtinchalik username beramiz (masalan, email prefiksi + id)
    op.execute(
        """
        UPDATE users
        SET username = COALESCE(
            NULLIF(split_part(email, '@', 1), ''),
            'user'
        ) || '_' || id::text
        WHERE username IS NULL
        """
    )

    # 3. Endi NOT NULL qilamiz va unique index qo'shamiz
    op.alter_column("users", "username", existing_type=sa.String(length=255), nullable=False)
    op.create_unique_constraint("uq_users_username", "users", ["username"])


def downgrade() -> None:
    op.drop_constraint("uq_users_username", "users", type_="unique")
    op.drop_column("users", "username")