"""Create a private production environment file without overwriting one."""

from __future__ import annotations

import argparse
import base64
import re
import secrets
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Create production .env secrets")
    parser.add_argument("--domain", required=True, help="Public DNS hostname pointed at the deployment VM")
    parser.add_argument("--admin-email", required=True, help="Initial administrator email")
    args = parser.parse_args()
    domain = args.domain.strip().lower()
    email = args.admin_email.strip().lower()
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,}", domain):
        parser.error("--domain must be a public DNS hostname")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        parser.error("--admin-email must be a valid email address")
    target = ROOT / ".env"
    signing_key = Ed25519PrivateKey.generate()
    private_pem = signing_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public_pem = signing_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    try:
        with target.open("x", encoding="utf-8") as stream:
            pairs = {
                "DOMAIN": domain,
                "POSTGRES_PASSWORD": secrets.token_urlsafe(36),
                "POSTGRES_READER_PASSWORD": secrets.token_urlsafe(36),
                "POSTGRES_AUTH_PASSWORD": secrets.token_urlsafe(36),
                "BACKEND_API_TOKEN": secrets.token_urlsafe(48),
                "CAUSALPIN_MASKING_KEY": secrets.token_urlsafe(48),
                "CAUSALPIN_SIGNING_PRIVATE_KEY_B64": base64.b64encode(private_pem).decode("ascii"),
                "CAUSALPIN_SIGNING_PUBLIC_KEY_B64": base64.b64encode(public_pem).decode("ascii"),
                "AUTH_SESSION_SECRET": secrets.token_urlsafe(48),
                "AUTH_ADMIN_NAME": "Incident Commander",
                "AUTH_ADMIN_EMAIL": email,
                "AUTH_ADMIN_PASSWORD": secrets.token_urlsafe(24),
                "AUTH_JUDGE_NAME": "Judge Explorer",
                "AUTH_JUDGE_EMAIL": "judge@causalpin.demo",
                "AUTH_JUDGE_PASSWORD": secrets.token_urlsafe(24),
                "SANDBOX_OPERATOR_TOKEN": secrets.token_urlsafe(48),
            }
            stream.write("\n".join(f"{key}={value}" for key, value in pairs.items()) + "\n")
        target.chmod(0o600)
    except FileExistsError:
        parser.error(".env already exists; it was left unchanged")
    print(f"Created {target}. Keep it private and store the generated admin password securely.")


if __name__ == "__main__":
    main()
