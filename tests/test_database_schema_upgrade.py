from sqlalchemy import create_engine, inspect

from app.database import create_db_and_tables


def test_existing_sqlite_services_table_gets_specs_column(tmp_path):
    database = tmp_path / "old-schema.db"
    old_engine = create_engine(f"sqlite:///{database}")
    with old_engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE services (id INTEGER PRIMARY KEY, code VARCHAR(50))"
        )
        connection.exec_driver_sql(
            "INSERT INTO services (id, code) VALUES (1, 'KEEP-ME')"
        )

    create_db_and_tables(old_engine)

    columns = {column["name"] for column in inspect(old_engine).get_columns("services")}
    assert "specs" in columns
    with old_engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT code, specs FROM services WHERE id = 1"
        ).one()
    assert row == ("KEEP-ME", "{}")
    old_engine.dispose()
