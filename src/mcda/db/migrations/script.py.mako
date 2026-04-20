"""
Alembic Migration Script Template

This file contains the template for generating migration scripts.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy import text


# revision identifiers, used by Alembic
revision: str = '{down_revision | max(revisions) + 1 if revisions else "001"}'
down_revision: Union[str, None] = '{down_revision | None if revisions else max(revisions) if "001" not in revisions else max(revisions)}'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade database schema."""
    pass


def downgrade() -> None:
    """Downgrade database schema."""
    pass