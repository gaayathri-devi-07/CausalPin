
import base64

import pytest

from backend.verification.app.signatures.canonicalization import (
    canonicalize_json,
)
from backend.verification.app.signatures.ed25519_signer import (
    Ed25519Signer,
)


@pytest.fixture
def signer():
    return Ed25519Signer()


@pytest.fixture
def key_paths(tmp_path):
    private_key = tmp_path / "private_key.pem"
    public_key = tmp_path / "public_key.pem"

    Ed25519Signer.generate_key_pair(
        str(private_key),
        str(public_key),
    )

    return private_key, public_key


def test_environment_keys_survive_a_new_signer(monkeypatch, key_paths):
    private_key, public_key = key_paths
    monkeypatch.setenv("CAUSALPIN_SIGNING_PRIVATE_KEY_B64", base64.b64encode(private_key.read_bytes()).decode())
    monkeypatch.setenv("CAUSALPIN_SIGNING_PUBLIC_KEY_B64", base64.b64encode(public_key.read_bytes()).decode())
    report = {"run_id": "persisted", "status": "DIAGNOSED"}
    signature = Ed25519Signer().sign_report(report, None)
    assert Ed25519Signer().verify_report(report, signature, None)
    assert not Ed25519Signer().verify_report({**report, "status": "changed"}, signature, None)


def test_canonicalization_is_deterministic():
    first = canonicalize_json({
        "name": "CausalPin",
        "version": 1,
    })

    second = canonicalize_json({
        "version": 1,
        "name": "CausalPin",
    })

    assert first == second


def test_canonicalization_returns_bytes():
    result = canonicalize_json({"status": "verified"})

    assert isinstance(result, bytes)


def test_canonicalization_rejects_non_dictionary():
    with pytest.raises(TypeError):
        canonicalize_json(["invalid"])


def test_key_pair_generation(key_paths):
    private_key, public_key = key_paths

    assert private_key.exists()
    assert public_key.exists()


def test_key_generation_refuses_to_overwrite(key_paths):
    private_key, public_key = key_paths

    with pytest.raises(FileExistsError):
        Ed25519Signer.generate_key_pair(
            str(private_key),
            str(public_key),
        )


def test_report_signing(signer, key_paths):
    private_key, _ = key_paths

    report = {
        "incident_id": "INC-001",
        "status": "verified",
        "root_cause": "Database connection failure",
    }

    signature = signer.sign_report(
        report,
        str(private_key),
    )

    assert signature["algorithm"] == "Ed25519"
    assert signature["signature"]
    assert signature["public_key_fingerprint"]


def test_valid_signature_verification(signer, key_paths):
    private_key, public_key = key_paths

    report = {
        "incident_id": "INC-002",
        "status": "verified",
    }

    signature = signer.sign_report(
        report,
        str(private_key),
    )

    result = signer.verify_report(
        report,
        signature,
        str(public_key),
    )

    assert result is True


def test_modified_report_fails_verification(signer, key_paths):
    private_key, public_key = key_paths

    report = {
        "incident_id": "INC-003",
        "status": "verified",
    }

    signature = signer.sign_report(
        report,
        str(private_key),
    )

    modified_report = {
        "incident_id": "INC-003",
        "status": "rejected",
    }

    result = signer.verify_report(
        modified_report,
        signature,
        str(public_key),
    )

    assert result is False


def test_wrong_public_key_fails_verification(signer, key_paths, tmp_path):
    private_key, public_key = key_paths

    report = {
        "incident_id": "INC-004",
        "status": "verified",
    }

    signature = signer.sign_report(
        report,
        str(private_key),
    )

    wrong_private = tmp_path / "wrong_private.pem"
    wrong_public = tmp_path / "wrong_public.pem"

    Ed25519Signer.generate_key_pair(
        str(wrong_private),
        str(wrong_public),
    )

    result = signer.verify_report(
        report,
        signature,
        str(wrong_public),
    )

    assert result is False
