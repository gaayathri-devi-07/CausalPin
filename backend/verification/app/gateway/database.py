
import psycopg
from psycopg import Connection

from backend.verification.app.config import settings
from backend.verification.app.gateway.sql_validator import validate_sql


def get_readonly_connection() -> Connection:
    """
    Establish a PostgreSQL connection using the dedicated
    read-only investigation account.
    """

    connection = psycopg.connect(
        settings.DATABASE_READONLY_URL,
        connect_timeout=5,
        application_name="causalpin-investigation",
    )

    # Enforce read-only mode for the current transaction.
    connection.execute("SET TRANSACTION READ ONLY")

    return connection


def check_database_connection() -> dict:
    """
    Check whether CausalPin can connect to PostgreSQL.
    """

    try:
        with get_readonly_connection() as connection:
            result = connection.execute(
                """
                SELECT
                    current_user,
                    current_database(),
                    current_setting('transaction_read_only');
                """
            ).fetchone()

            return {
                "connected": True,
                "database_user": result[0],
                "database_name": result[1],
                "transaction_read_only": result[2],
            }

    except psycopg.Error as error:
        return {
            "connected": False,
            "error": str(error),
        }


def execute_readonly_query(
    query: str,
    parameters: tuple = (),
) -> list[dict]:
    """
    Validate and execute a read-only SQL query.

    All investigation queries must pass through this function.
    """

    # First, validate the SQL query.
    validation = validate_sql(query)

    if not validation.allowed:
        raise ValueError(
            f"SQL query rejected: {validation.reason}"
        )

    if not validation.normalized_sql:
        raise ValueError(
            "SQL validation did not produce a safe query."
        )

    # Execute only the validated query.
    with get_readonly_connection() as connection:

        cursor = connection.execute(
            validation.normalized_sql,
            parameters,
        )

        columns = [
            column.name
            for column in cursor.description
        ]

        rows = cursor.fetchall()

        return [
            dict(zip(columns, row))
            for row in rows
        ]
