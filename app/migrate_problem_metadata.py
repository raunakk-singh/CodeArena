"""Add the problem metadata columns required by the current ORM."""

from sqlalchemy import inspect, text

from .database import engine


ADDITIONAL_COLUMNS = {
    "original_id": "VARCHAR(255)",
    "time_limit": "DOUBLE PRECISION",
    "memory_limit": "INTEGER",
    "execution_mode": "VARCHAR(20)",
    "starter_code": "JSON",
}


def upgrade(database_engine=engine):
    if database_engine.dialect.name != "postgresql":
        raise RuntimeError("The problem metadata migration requires PostgreSQL.")

    added_columns = set()
    with database_engine.begin() as connection:
        inspector = inspect(connection)
        if not inspector.has_table("problems"):
            raise RuntimeError("The PostgreSQL problems table does not exist.")

        columns = {
            column["name"]
            for column in inspector.get_columns("problems")
        }

        if "memory_limit_mb" in columns:
            unrepresentable_limits = connection.execute(
                text(
                    "SELECT id, memory_limit_mb FROM problems "
                    "WHERE memory_limit_mb IS NOT NULL AND "
                    "(memory_limit_mb::numeric * 1024 > 2147483647 OR "
                    "memory_limit_mb::numeric * 1024 < -2147483648) "
                    "ORDER BY id"
                )
            ).all()
            if unrepresentable_limits:
                details = ", ".join(
                    f"id={problem_id} (memory_limit_mb={memory_limit_mb})"
                    for problem_id, memory_limit_mb in unrepresentable_limits
                )
                raise RuntimeError(
                    "Cannot convert memory_limit_mb to KiB without exceeding "
                    "PostgreSQL INTEGER range. Review these problem records: "
                    f"{details}"
                )

        for name, definition in ADDITIONAL_COLUMNS.items():
            if name not in columns:
                connection.execute(
                    text(f"ALTER TABLE problems ADD COLUMN {name} {definition}")
                )
                added_columns.add(name)

        columns = {
            column["name"]
            for column in inspect(connection).get_columns("problems")
        }

        null_tags = connection.execute(
            text("SELECT id FROM problems WHERE tags IS NULL ORDER BY id")
        ).all()
        if null_tags:
            problem_ids = ", ".join(str(row[0]) for row in null_tags)
            raise RuntimeError(
                "Cannot set tags NOT NULL without changing existing tag data. "
                f"Review problems with NULL tags: {problem_ids}"
            )
        connection.execute(
            text("ALTER TABLE problems ALTER COLUMN tags SET DEFAULT '[]'::json")
        )
        connection.execute(
            text("ALTER TABLE problems ALTER COLUMN tags SET NOT NULL")
        )

        if "time_limit_ms" in columns:
            connection.execute(
                text(
                    "UPDATE problems "
                    "SET time_limit = CASE "
                    "WHEN time_limit_ms > 0 "
                    "THEN time_limit_ms::double precision / 1000.0 "
                    "ELSE 2.0 END "
                    "WHERE time_limit IS NULL"
                )
            )
        connection.execute(
            text("UPDATE problems SET time_limit = 2.0 WHERE time_limit IS NULL")
        )
        connection.execute(
            text("ALTER TABLE problems ALTER COLUMN time_limit SET DEFAULT 2.0")
        )
        connection.execute(
            text("ALTER TABLE problems ALTER COLUMN time_limit SET NOT NULL")
        )

        if "memory_limit_mb" in columns:
            connection.execute(
                text(
                    "UPDATE problems "
                    "SET memory_limit = CASE "
                    "WHEN memory_limit_mb > 0 "
                    "THEN (memory_limit_mb::bigint * 1024)::integer "
                    "ELSE 128000 END "
                    "WHERE memory_limit IS NULL"
                )
            )
        connection.execute(
            text(
                "UPDATE problems SET memory_limit = 128000 "
                "WHERE memory_limit IS NULL"
            )
        )
        connection.execute(
            text("ALTER TABLE problems ALTER COLUMN memory_limit SET DEFAULT 128000")
        )
        connection.execute(
            text("ALTER TABLE problems ALTER COLUMN memory_limit SET NOT NULL")
        )

        connection.execute(
            text(
                "UPDATE problems SET execution_mode = 'stdin' "
                "WHERE execution_mode IS NULL"
            )
        )
        connection.execute(
            text(
                "ALTER TABLE problems "
                "ALTER COLUMN execution_mode SET DEFAULT 'stdin'"
            )
        )
        connection.execute(
            text("ALTER TABLE problems ALTER COLUMN execution_mode SET NOT NULL")
        )

        duplicate = connection.execute(
            text(
                "SELECT source, original_id FROM problems "
                "WHERE original_id IS NOT NULL "
                "GROUP BY source, original_id "
                "HAVING COUNT(*) > 1 LIMIT 1"
            )
        ).first()
        if duplicate:
            raise RuntimeError(
                "Duplicate (source, original_id) values exist; "
                "the unique index was not created."
            )

        inspector = inspect(connection)
        unique_column_sets = {
            frozenset(constraint.get("column_names") or [])
            for constraint in inspector.get_unique_constraints("problems")
        }
        unique_column_sets.update(
            frozenset(index.get("column_names") or [])
            for index in inspector.get_indexes("problems")
            if index.get("unique")
        )
        if frozenset(("source", "original_id")) not in unique_column_sets:
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX uq_problems_source_original_id "
                    "ON problems (source, original_id)"
                )
            )

    return added_columns


if __name__ == "__main__":
    changed = upgrade()
    print(
        "Problem metadata schema ready; added columns: "
        f"{', '.join(sorted(changed)) or 'none'}."
    )
