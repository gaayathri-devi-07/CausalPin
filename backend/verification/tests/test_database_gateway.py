
import pytest

from backend.verification.app.gateway.database import execute_readonly_query


def test_executes_safe_select():
    result = execute_readonly_query("SELECT 1 AS test_value")

    assert result == [{"test_value": 1}]


def test_executes_select_with_parameter():
    result = execute_readonly_query(
        "SELECT %s::integer AS test_value",
        (42,),
    )

    assert result == [{"test_value": 42}]


def test_rejects_update_before_execution():
    with pytest.raises(ValueError, match="SQL query rejected"):
        execute_readonly_query(
            "UPDATE incidents SET status = 'closed'"
        )


def test_rejects_delete_before_execution():
    with pytest.raises(ValueError, match="SQL query rejected"):
        execute_readonly_query(
            "DELETE FROM incidents"
        )


def test_rejects_unapproved_function():
    with pytest.raises(ValueError, match="SQL query rejected"):
        execute_readonly_query("SELECT pg_sleep(5)")
