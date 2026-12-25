
from backend.verification.app.security.data_masking import DataMasker


masker = DataMasker()


def test_masks_email():
    result = masker.mask_pii(
        "Contact user@gmail.com for support"
    )

    assert "user@gmail.com" not in result
    assert "[EMAIL_1]" in result


def test_masks_secret_key():
    result = masker.mask_secrets(
        "api_key=example_secret_12345"
    )

    assert "example_secret_12345" not in result
    assert "[SECRET_1]" in result


def test_masks_password():
    result = masker.mask_secrets(
        "password=mySecretPassword123"
    )

    assert "mySecretPassword123" not in result
    assert "[PASSWORD_1]" in result


def test_masks_bearer_token():
    result = masker.mask_secrets(
        "Authorization: Bearer abcdefghijklmnopqrstuvwxyz123"
    )

    assert "abcdefghijklmnopqrstuvwxyz123" not in result
    assert "[TOKEN_1]" in result


def test_empty_text():
    assert masker.mask_sensitive_data("") == ""


def test_rejects_non_string():
    import pytest

    with pytest.raises(TypeError):
        masker.mask_sensitive_data(123)


def test_repeated_email_gets_same_identifier():
    result = masker.mask_sensitive_data(
        "Contact user@gmail.com and user@gmail.com"
    )

    assert result.count("[EMAIL_1]") == 2
    assert "user@gmail.com" not in result


def test_different_emails_get_different_identifiers():
    result = masker.mask_sensitive_data(
        "Contact user@gmail.com and test@gmail.com"
    )

    assert "[EMAIL_1]" in result
    assert "[EMAIL_2]" in result
    assert "user@gmail.com" not in result
    assert "test@gmail.com" not in result


def test_numbering_is_separate_by_category():
    result = masker.mask_sensitive_data(
        "Email user@gmail.com and phone 9876543210"
    )

    assert "[EMAIL_1]" in result
    assert "[PHONE_1]" in result


def test_repeated_secret_gets_same_identifier():
    result = masker.mask_secrets(
        "api_key=secret12345 access_token=secret12345"
    )

    assert result.count("[SECRET_1]") == 2


def test_different_secrets_get_different_identifiers():
    result = masker.mask_secrets(
        "api_key=secret12345 secret_key=anotherSecret678"
    )

    assert "[SECRET_1]" in result
    assert "[SECRET_2]" in result


def test_repeated_password_gets_same_identifier():
    result = masker.mask_secrets(
        "password=hello123 pwd=hello123"
    )

    assert result.count("[PASSWORD_1]") == 2


def test_numbering_restarts_for_new_operation():
    first = masker.mask_sensitive_data(
        "user@gmail.com"
    )

    second = masker.mask_sensitive_data(
        "test@gmail.com"
    )

    assert "[EMAIL_1]" in first
    assert "[EMAIL_1]" in second

def test_persistent_email_identifier_is_stable():
    masker = DataMasker(
        persistent_key="test-masking-key-12345678901234567890"
    )

    first = masker.mask_sensitive_data(
        "Contact user@gmail.com"
    )

    second = masker.mask_sensitive_data(
        "Another report mentions user@gmail.com"
    )

    assert first == f"Contact {first.split()[-1]}"
    assert first.split()[-1] == second.split()[-1]


def test_persistent_identifiers_differ_for_different_emails():
    masker = DataMasker(
        persistent_key="test-masking-key-12345678901234567890"
    )

    first = masker.mask_sensitive_data("user@gmail.com")
    second = masker.mask_sensitive_data("test@gmail.com")

    assert first != second


def test_persistent_identifiers_are_category_specific():
    masker = DataMasker(
        persistent_key="test-masking-key-12345678901234567890"
    )

    email = masker.mask_sensitive_data("user@gmail.com")
    secret = masker.mask_sensitive_data("api_key=user@gmail.com")

    assert email != secret


def test_persistent_identifier_survives_new_instance():
    key = "test-masking-key-12345678901234567890"

    first_masker = DataMasker(persistent_key=key)
    second_masker = DataMasker(persistent_key=key)

    first = first_masker.mask_sensitive_data("user@gmail.com")
    second = second_masker.mask_sensitive_data("user@gmail.com")

    assert first == second
