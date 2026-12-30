"""Database connection settings."""

import os

from sqlalchemy import Engine, create_engine

# The database in compose.yaml. Not a secret: it is local and holds invented data.
LOCAL_URL = "postgresql+psycopg://tours:tours@127.0.0.1:5433/tours"


def database_url() -> str:
    return os.environ.get("DATABASE_URL", LOCAL_URL)


def make_engine(url: str | None = None) -> Engine:
    return create_engine(url or database_url(), connect_args={"connect_timeout": 5})
