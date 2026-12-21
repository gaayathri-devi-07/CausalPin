
import hashlib


def calculate_sha256(content: str) -> str:
    """
    Generate a SHA-256 hash for evidence content.
    """

    if not isinstance(content, str):
        raise TypeError("Evidence content must be a string.")

    content_bytes = content.encode("utf-8")

    return hashlib.sha256(content_bytes).hexdigest()


def verify_sha256(content: str, expected_hash: str) -> bool:
    """
    Verify whether evidence content matches its expected hash.
    """

    if not isinstance(expected_hash, str):
        raise TypeError("Expected hash must be a string.")

    actual_hash = calculate_sha256(content)

    return actual_hash == expected_hash

