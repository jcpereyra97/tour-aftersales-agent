from alembic import context

from tour_aftersales_agent.database import make_engine
from tour_aftersales_agent.models import Base


def run_migrations() -> None:
    # Tests pass their own URL. Otherwise it comes from the environment.
    engine = make_engine(context.config.attributes.get("url"))
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported")
run_migrations()
