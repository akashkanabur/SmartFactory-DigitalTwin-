
import sqlite3

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import inspect, text

from src.database.database import (
    Base,
    engine,
    DB_PATH
)

from src.database.models import (
    Telemetry,
    Alert
)


# ==========================================
# PRODUCTION TELEMETRY COLUMNS
# ==========================================

COLUMNS = {

    "planned_seconds":
        "REAL NOT NULL DEFAULT 0",

    "running_seconds":
        "REAL NOT NULL DEFAULT 0",

    "total_units":
        "INTEGER NOT NULL DEFAULT 0",

    "good_units":
        "INTEGER NOT NULL DEFAULT 0",

    "ideal_units":
        "REAL NOT NULL DEFAULT 0",

    "energy_kwh":
        "REAL NOT NULL DEFAULT 0"
}


# ==========================================
# DATABASE BACKUP
# ==========================================

def backup_database():

    if not DB_PATH.exists():

        print("No existing database to back up")

        return None

    backup_dir = (
        DB_PATH.parent / "backups"
    )

    backup_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    backup_path = backup_dir / (
        f"smart_factory_{timestamp}.db"
    )

    source = sqlite3.connect(
        str(DB_PATH),
        timeout=30
    )

    try:

        destination = sqlite3.connect(
            str(backup_path)
        )

        try:

            source.backup(destination)

        finally:

            destination.close()

    finally:

        source.close()

    print("Database backup created:")

    print(backup_path)

    return backup_path


# ==========================================
# DATABASE INTEGRITY CHECK
# ==========================================

def verify_integrity():

    with engine.connect() as connection:

        results = connection.execute(

            text("PRAGMA integrity_check")

        ).scalars().all()

    if results != ["ok"]:

        raise RuntimeError(
            f"Database integrity check failed: "
            f"{results}"
        )

    print("Database integrity: PASSED")


# ==========================================
# MIGRATE PRODUCTION COLUMNS
# ==========================================

def migrate_production_columns():

    added = 0

    skipped = 0

    with engine.begin() as connection:

        existing = {

            column["name"]

            for column in inspect(
                connection
            ).get_columns("telemetry")
        }

        for name, definition in COLUMNS.items():

            if name not in existing:

                connection.execute(

                    text(
                        f"ALTER TABLE telemetry "
                        f"ADD COLUMN {name} "
                        f"{definition}"
                    )
                )

                print("Added column:", name)

                added += 1

            else:

                print("Already exists:", name)

                skipped += 1

    return added, skipped


# ==========================================
# CREATE MISSING DATABASE INDEXES
# ==========================================

def migrate_indexes():

    created = 0

    skipped = 0

    with engine.begin() as connection:

        for model in (Telemetry, Alert):

            table = model.__table__

            existing_indexes = {

                index["name"]

                for index in inspect(
                    connection
                ).get_indexes(table.name)
            }

            for index in sorted(
                table.indexes,
                key=lambda item: item.name
            ):

                if index.name in existing_indexes:

                    print(
                        "Index already exists:",
                        index.name
                    )

                    skipped += 1

                    continue

                index.create(
                    bind=connection,
                    checkfirst=True
                )

                print(
                    "Created index:",
                    index.name
                )

                created += 1

    return created, skipped


# ==========================================
# VERIFY DATABASE SCHEMA
# ==========================================

def verify_schema():

    inspector = inspect(engine)

    existing_tables = set(
        inspector.get_table_names()
    )

    missing_constraints = []

    for model in (Telemetry, Alert):

        table = model.__table__

        if table.name not in existing_tables:

            raise RuntimeError(
                f"Missing table: {table.name}"
            )

        existing_columns = {

            column["name"]

            for column in inspector.get_columns(
                table.name
            )
        }

        expected_columns = {

            column.name

            for column in table.columns
        }

        missing_columns = (

            expected_columns
            - existing_columns
        )

        if missing_columns:

            raise RuntimeError(
                f"{table.name}: missing columns "
                f"{sorted(missing_columns)}"
            )

        existing_checks = {

            constraint["name"]

            for constraint in
            inspector.get_check_constraints(
                table.name
            )
        }

        existing_unique = {

            constraint["name"]

            for constraint in
            inspector.get_unique_constraints(
                table.name
            )
        }

        existing_constraints = (

            existing_checks
            | existing_unique
        )

        from sqlalchemy import (
            CheckConstraint,
            UniqueConstraint
        )

        for constraint in table.constraints:

            if not isinstance(
                constraint,
                (CheckConstraint, UniqueConstraint)
            ):

                continue

            if (
                constraint.name
                and constraint.name
                not in existing_constraints
            ):

                missing_constraints.append(
                    f"{table.name}: "
                    f"{constraint.name}"
                )

        print(
            f"Table verified: {table.name} "
            f"({len(expected_columns)} required columns)"
        )

    return missing_constraints


# ==========================================
# DATABASE MIGRATION
# ==========================================

def migrate_database():

    print("=" * 60)

    print("SMART FACTORY DATABASE MIGRATION")

    print("=" * 60)

    print("Database:", DB_PATH)

    try:

        # Preserve existing historical data.

        if DB_PATH.exists():

            verify_integrity()

            backup_database()

        # Create missing tables.

        Base.metadata.create_all(
            bind=engine
        )

        print("\n--- PRODUCTION COLUMNS ---")

        columns_added, columns_skipped = (
            migrate_production_columns()
        )

        print("\n--- DATABASE INDEXES ---")

        indexes_added, indexes_skipped = (
            migrate_indexes()
        )

        print("\n--- SCHEMA VERIFICATION ---")

        missing_constraints = verify_schema()

        print("\n--- INTEGRITY VERIFICATION ---")

        verify_integrity()

        print("\n" + "=" * 60)

        print("MIGRATION SUMMARY")

        print("=" * 60)

        print(
            "Columns added:",
            columns_added
        )

        print(
            "Columns already present:",
            columns_skipped
        )

        print(
            "Indexes created:",
            indexes_added
        )

        print(
            "Indexes already present:",
            indexes_skipped
        )

        if missing_constraints:

            print(
                "\nWARNING: Existing database "
                "is missing newer constraints."
            )

            for constraint in missing_constraints:

                print(" -", constraint)

            print(
                "\nSQLite requires table rebuilding "
                "to add these constraints."
            )

            print(
                "Existing data has been preserved."
            )

            print(
                "Migration completed with warnings."
            )

        else:

            print(
                "\nMigration completed successfully."
            )

        print("=" * 60)

    except Exception as error:

        print("\nMigration failed:", error)

        raise

    finally:

        engine.dispose()


# ==========================================
# SCRIPT ENTRY POINT
# ==========================================

if __name__ == "__main__":

    migrate_database()
