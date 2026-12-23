from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app.db import get_engine
from app.ledger.models import Base


def test_migrations_match_the_models(env, tmp_path):
    Base.metadata.drop_all(get_engine())
    command.upgrade(Config("alembic.ini"), "head")
    with get_engine().connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        names = {i["name"] for i in inspect(c).get_indexes("bookings")}
    assert "uq_one_live_booking_per_ndr" in names
