"""Generate a stable Ed25519 key pair for private deployment configuration."""

from __future__ import annotations

import base64
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


target = Path(__file__).resolve().parents[1] / ".env.signing"
private = Ed25519PrivateKey.generate()
private_pem = private.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
public_pem = private.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
)
with target.open("x", encoding="utf-8") as stream:
    stream.write("CAUSALPIN_SIGNING_PRIVATE_KEY_B64=" + base64.b64encode(private_pem).decode("ascii") + "\n")
    stream.write("CAUSALPIN_SIGNING_PUBLIC_KEY_B64=" + base64.b64encode(public_pem).decode("ascii") + "\n")
try:
    target.chmod(0o600)
except OSError:
    pass
print(f"Created {target}. Copy its two values into Render secrets and keep the file private.")
