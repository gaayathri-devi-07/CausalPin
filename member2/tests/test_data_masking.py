
from member2.app.security.data_masking import DataMasker


masker = DataMasker()


def test_masks_email():
    result = masker.mask_pii(
        "Contact user@gmail.com for support"
    )

    assert "user@gmail.com" not in result
    assert "[EMAIL_REDACTED]" in result


def test_masks_secret_key():
    result = masker.mask_secrets(
        "api_key=example_secret_12345"
    )

    assert "example_secret_12345" not in result
    assert "[SECRET_REDACTED]" in result


def test_masks_password():
    result = masker.mask_secrets(
        "password=mySecretPassword123"
    )

    assert "mySecretPassword123" not in result
    assert "[PASSWORD_REDACTED]" in result


def test_masks_bearer_token():
    result = masker.mask_secrets(
        "Authorization: Bearer abcdefghijklmnopqrstuvwxyz123"
    )

    assert "abcdefghijklmnopqrstuvwxyz123" not in result
    assert "[TOKEN_REDACTED]" in result


def test_empty_text():
    assert masker.mask_sensitive_data("") == ""


def test_rejects_non_string():
    import pytest

    with pytest.raises(TypeError):
        masker.mask_sensitive_data(123)
