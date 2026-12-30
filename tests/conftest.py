from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

from tour_aftersales_agent.database import database_url, make_engine

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"


@pytest.fixture(scope="session")
def alembic_config():
    """Create an empty test database, apart from the development one."""
    url = make_url(database_url())
    test_name = f"{url.database}_test"

    admin = make_engine().execution_options(isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{test_name}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{test_name}"'))
    admin.dispose()

    config = Config(toml_file=PYPROJECT)
    test_url = url.set(database=test_name)
    config.attributes["url"] = test_url.render_as_string(hide_password=False)
    return config


@pytest.fixture(scope="session")
def engine(alembic_config):
    command.upgrade(alembic_config, "head")
    engine = make_engine(alembic_config.attributes["url"])
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    """A session whose changes are rolled back after each test, even if it commits."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()
