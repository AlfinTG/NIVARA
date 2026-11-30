from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.models.orm.reference import Department, RootCause
from app.models.orm.users import User
from scripts.seed import seed_data


def test_seed_creates_records_and_is_idempotent(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "seed_test.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("DEMO_USER_PASSWORD", "SecretDemoPw123!")

    # Run migration first to create tables
    backend_dir = Path(__file__).resolve().parent.parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(alembic_cfg, "head")

    # Run seed first time
    seed_data(reset=False)

    engine = create_engine(db_url)
    SessionTest = sessionmaker(bind=engine)
    session: Session = SessionTest()

    root_causes_count = session.query(RootCause).count()
    users_count = session.query(User).count()
    depts_count = session.query(Department).count()

    assert root_causes_count == 9
    assert users_count == 3
    assert depts_count == 3

    # Run seed second time (idempotency check)
    seed_data(reset=False)

    assert session.query(RootCause).count() == 9
    assert session.query(User).count() == 3
    assert session.query(Department).count() == 3

    session.close()


def test_alembic_migration_upgrade_and_downgrade(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    backend_dir = Path(__file__).resolve().parent.parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    engine = create_engine(db_url)

    # 1. Upgrade from empty to head
    command.upgrade(alembic_cfg, "head")
    inspector = inspect(engine)
    tables = inspector.get_table_names()

    expected_tables = {
        "departments",
        "categories",
        "service_standards",
        "root_causes",
        "users",
        "clusters",
        "complaints",
        "reviews",
        "interventions",
        "alerts",
        "audit_log",
        "pipeline_runs",
        "alembic_version",
    }
    assert expected_tables.issubset(set(tables))

    # 2. Downgrade cleanly to base
    command.downgrade(alembic_cfg, "base")
    inspector_after_downgrade = inspect(engine)
    remaining_tables = inspector_after_downgrade.get_table_names()
    assert "users" not in remaining_tables
    assert "clusters" not in remaining_tables
    assert "complaints" not in remaining_tables
    assert "departments" not in remaining_tables

    # 3. Upgrade back to head
    command.upgrade(alembic_cfg, "head")
    inspector_reup = inspect(engine)
    assert expected_tables.issubset(set(inspector_reup.get_table_names()))
