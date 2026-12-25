
from backend.verification.app.gateway.database import check_database_connection


def test_database_connection():
    result = check_database_connection()

    assert result["connected"] is True
    assert result["database_user"] == "causalpin_reader"
    assert result["database_name"] == "causalpin"
    assert result["transaction_read_only"] == "on"
