"""The migrations against a real MySQL 9.7: from an empty database, back down, and
that the result is exactly what the models describe."""

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text

from feedback_insights import migrate
from feedback_insights.models import Base
from feedback_insights.vocabulary import TOPIC_LABELS

pytestmark = pytest.mark.mysql

CORE_TABLES = {"topic", "feedback", "feedback_topic"}


def _tables(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def test_upgrade_from_empty_matches_the_models(mysql_engine: Engine) -> None:
    migrate.downgrade(mysql_engine, "base")
    assert _tables(mysql_engine) & CORE_TABLES == set()

    migrate.upgrade(mysql_engine)

    assert _tables(mysql_engine) >= CORE_TABLES
    with mysql_engine.connect() as conn:
        # No difference between the migrated schema and the models: a model
        # change without a migration (or the other way round) fails here.
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_downgrade_removes_everything_and_upgrade_works_again(mysql_engine: Engine) -> None:
    migrate.upgrade(mysql_engine)
    migrate.downgrade(mysql_engine, "base")
    assert _tables(mysql_engine) & CORE_TABLES == set()
    migrate.upgrade(mysql_engine)
    assert _tables(mysql_engine) >= CORE_TABLES


def test_upgrade_twice_changes_nothing(mysql_engine: Engine) -> None:
    # A retried Kubernetes Job runs migrate again on an up-to-date database.
    migrate.upgrade(mysql_engine)
    migrate.upgrade(mysql_engine)
    with mysql_engine.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0001"


def test_topic_rows_equal_the_vocabulary(mysql_engine: Engine) -> None:
    migrate.upgrade(mysql_engine)
    with mysql_engine.connect() as conn:
        rows = conn.execute(text("SELECT id, code, label FROM topic ORDER BY id")).all()
    expected = [(i, code.value, label) for i, (code, label) in enumerate(TOPIC_LABELS.items(), 1)]
    assert [tuple(r) for r in rows] == expected


def test_check_constraints_have_their_fixed_names(mysql_engine: Engine) -> None:
    migrate.upgrade(mysql_engine)
    with mysql_engine.connect() as conn:
        names = set(
            conn.execute(
                text(
                    "SELECT CONSTRAINT_NAME FROM information_schema.CHECK_CONSTRAINTS"
                    " WHERE CONSTRAINT_SCHEMA = DATABASE()"
                )
            ).scalars()
        )
    assert names == {
        "ck_feedback_channel",
        "ck_feedback_status",
        "ck_feedback_sentiment",
        "ck_feedback_urgency",
        "ck_feedback_rating_range",
        "ck_feedback_sentiment_score_range",
        "ck_feedback_topic_source",
        "ck_feedback_topic_confidence_range",
    }


def test_tables_use_utf8mb4(mysql_engine: Engine) -> None:
    migrate.upgrade(mysql_engine)
    with mysql_engine.connect() as conn:
        collations = set(
            conn.execute(
                text(
                    "SELECT TABLE_COLLATION FROM information_schema.TABLES"
                    " WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN :names"
                ),
                {"names": tuple(CORE_TABLES)},
            ).scalars()
        )
    assert collations == {"utf8mb4_0900_ai_ci"}


def test_a_second_migrate_waits_for_the_lock(mysql_engine: Engine) -> None:
    with mysql_engine.connect() as holder:
        holder.execute(text("SELECT GET_LOCK(:name, 0)"), {"name": migrate.LOCK_NAME})
        with pytest.raises(RuntimeError, match="holds the lock"):
            migrate.upgrade(mysql_engine, lock_timeout=1)
        holder.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": migrate.LOCK_NAME})
