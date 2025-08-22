from sqlalchemy import inspect
from app.db.session import engine


def check_migrations():
    """Check if required tables exist in the database."""
    inspector = inspect(engine)
    required_tables = ["users", "user_photos"]  # Add all required table names here

    existing_tables = inspector.get_table_names()
    missing_tables = [
        table for table in required_tables if table not in existing_tables
    ]

    if missing_tables:
        raise RuntimeError(
            f"The following required tables are missing: {', '.join(missing_tables)}. "
            "Please run the migrations using Alembic before starting the server."
        )


if __name__ == "__main__":
    try:
        check_migrations()
        print("All required tables are present.")
    except RuntimeError as e:
        print(f"Error: {e}")
        exit(1)
