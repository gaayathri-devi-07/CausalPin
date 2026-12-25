
import pytest

from backend.verification.app.evidence.hashing import (
    calculate_sha256,
    verify_sha256,
)


def test_generates_sha256_hash():
    result = calculate_sha256("Database connection failed")

    assert len(result) == 64


def test_same_content_generates_same_hash():
    first = calculate_sha256("Database connection failed")
    second = calculate_sha256("Database connection failed")

    assert first == second


def test_different_content_generates_different_hash():
    first = calculate_sha256("Database connection failed")
    second = calculate_sha256("Database connection recovered")

    assert first != second


def test_verifies_correct_hash():
    content = "Database connection failed"
    expected_hash = calculate_sha256(content)

    assert verify_sha256(content, expected_hash) is True


def test_detects_modified_content():
    original_hash = calculate_sha256("Database connection failed")

    assert verify_sha256(
        "Database connection recovered",
        original_hash,
    ) is False


def test_rejects_non_string_content():
    with pytest.raises(TypeError):
        calculate_sha256(123)
