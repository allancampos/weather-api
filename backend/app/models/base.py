from datetime import datetime
from uuid import UUID, uuid7

from sqlalchemy import DateTime, MetaData, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Without fixed names PostgreSQL invents them, and a later migration cannot refer to them.
NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
}


class Base(DeclarativeBase):
    # Write check constraints in __table_args__. Alembic ignores those written inside a column.
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    # Every datetime column keeps its time zone. In PostgreSQL, TEXT is as fast as VARCHAR(n).
    type_annotation_map = {datetime: DateTime(timezone=True), str: Text()}  # noqa: RUF012


class UUIDPrimaryKey:
    """UUIDv7 starts with a timestamp, so new rows land together at the end of the index."""

    # Created in Python, not by PostgreSQL's uuidv7(), which exists only from version 18.
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7, sort_order=-1)


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), sort_order=1)
