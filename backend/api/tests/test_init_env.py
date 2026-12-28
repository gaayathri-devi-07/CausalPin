"""A new Compose environment must include a stable deploy signing identity."""

from __future__ import annotations

import sys

import pytest

from backend.verification.app.signatures.ed25519_signer import Ed25519Signer
from scripts import init_env


def test_new_environment_has_matching_signing_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(init_env, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["init_env.py", "--domain", "demo.localhost", "--admin-email", "admin@example.com"])
    init_env.main()
    values = dict(line.split("=", 1) for line in (tmp_path / ".env").read_text().splitlines())
    monkeypatch.setenv("CAUSALPIN_SIGNING_PRIVATE_KEY_B64", values["CAUSALPIN_SIGNING_PRIVATE_KEY_B64"])
    monkeypatch.setenv("CAUSALPIN_SIGNING_PUBLIC_KEY_B64", values["CAUSALPIN_SIGNING_PUBLIC_KEY_B64"])
    assert Ed25519Signer.environment_key_pair() is not None
    with pytest.raises(SystemExit):
        init_env.main()
