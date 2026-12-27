
from backend.verification.app.gateway.sql_validator import validate_sql


def test_allows_select_query():
    result = validate_sql("SELECT * FROM incidents")

    assert result.allowed is True


def test_allows_select_with_where():
    result = validate_sql(
        "SELECT id, status FROM incidents WHERE status = 'open'"
    )

    assert result.allowed is True


def test_rejects_insert():
    result = validate_sql(
        "INSERT INTO incidents (id) VALUES (1)"
    )

    assert result.allowed is False


def test_rejects_update():
    result = validate_sql(
        "UPDATE incidents SET status = 'closed'"
    )

    assert result.allowed is False


def test_rejects_delete():
    result = validate_sql(
        "DELETE FROM incidents"
    )

    assert result.allowed is False


def test_rejects_drop():
    result = validate_sql(
        "DROP TABLE incidents"
    )

    assert result.allowed is False


def test_rejects_multiple_statements():
    result = validate_sql(
        "SELECT * FROM incidents; DELETE FROM incidents"
    )

    assert result.allowed is False


def test_rejects_empty_query():
    result = validate_sql("")

    assert result.allowed is False


def test_rejects_select_into():
    result = validate_sql(
        "SELECT * INTO copied_incidents FROM incidents"
    )

    assert result.allowed is False


def test_rejects_for_update():
    result = validate_sql(
        "SELECT * FROM incidents FOR UPDATE"
    )

    assert result.allowed is False

def test_rejects_data_modifying_cte():
    result = validate_sql(
        """
        WITH changed AS (
            DELETE FROM incidents RETURNING *
        )
        SELECT * FROM changed
        """
    )

    assert result.allowed is False


def test_rejects_for_share():
    result = validate_sql(
        "SELECT * FROM incidents FOR SHARE"
    )

    assert result.allowed is False


def test_rejects_for_no_key_update():
    result = validate_sql(
        "SELECT * FROM incidents FOR NO KEY UPDATE"
    )

    assert result.allowed is False


def test_rejects_copy_command():
    result = validate_sql(
        "COPY incidents TO '/tmp/incidents.csv'"
    )

    assert result.allowed is False

def test_allows_count_function():
    result = validate_sql(
        "SELECT COUNT(*) FROM incidents"
    )

    assert result.allowed is True


def test_allows_lower_function():
    result = validate_sql(
        "SELECT LOWER(status) FROM incidents"
    )

    assert result.allowed is True


def test_rejects_unapproved_function():
    result = validate_sql(
        "SELECT pg_sleep(10)"
    )

    assert result.allowed is False


def test_rejects_version_function():
    result = validate_sql(
        "SELECT version()"
    )

    assert result.allowed is False


def test_allows_parameterized_boolean_filters_for_live_evidence():
    result = validate_sql(
        "SELECT evidence_id FROM incident_evidence WHERE service = %s "
        "AND (%s IS NULL OR event_time >= %s)"
    )
    assert result.allowed is True
