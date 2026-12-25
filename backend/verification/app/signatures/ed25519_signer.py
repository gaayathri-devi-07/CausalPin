
import base64
import hashlib

from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from backend.verification.app.signatures.canonicalization import (
    canonicalize_json,
)


class Ed25519Signer:
    """
    Generates Ed25519 keys, signs canonical JSON reports,
    and verifies detached digital signatures.
    """

    ALGORITHM = "Ed25519"

    @staticmethod
    def generate_key_pair(
        private_key_path: str,
        public_key_path: str,
    ) -> None:

        private_path = Path(private_key_path)
        public_path = Path(public_key_path)

        if private_path.exists() or public_path.exists():
            raise FileExistsError(
                "A key file already exists. Refusing to overwrite it."
            )

        private_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        public_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()

        private_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )

        public_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

        try:
            with private_path.open("xb") as file:
                file.write(private_bytes)

            try:
                with public_path.open("xb") as file:
                    file.write(public_bytes)

            except Exception:
                private_path.unlink(missing_ok=True)
                raise

        except Exception:
            raise

        # Restrict permissions where the operating system supports it.
        try:
            private_path.chmod(0o600)
        except OSError:
            pass

    @staticmethod
    def load_private_key(
        private_key_path: str,
    ) -> Ed25519PrivateKey:

        with Path(private_key_path).open("rb") as file:
            key = serialization.load_pem_private_key(
                file.read(),
                password=None,
            )

        if not isinstance(key, Ed25519PrivateKey):
            raise TypeError("The supplied key is not an Ed25519 private key.")

        return key

    @staticmethod
    def load_public_key(
        public_key_path: str,
    ) -> Ed25519PublicKey:

        with Path(public_key_path).open("rb") as file:
            key = serialization.load_pem_public_key(file.read())

        if not isinstance(key, Ed25519PublicKey):
            raise TypeError("The supplied key is not an Ed25519 public key.")

        return key

    @staticmethod
    def get_public_key_fingerprint(
        public_key: Ed25519PublicKey,
    ) -> str:

        public_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

        return hashlib.sha256(public_bytes).hexdigest()

    def sign_report(
        self,
        report: dict,
        private_key_path: str,
    ) -> dict:

        private_key = self.load_private_key(private_key_path)

        canonical_report = canonicalize_json(report)

        signature_bytes = private_key.sign(canonical_report)

        public_key = private_key.public_key()

        return {
            "algorithm": self.ALGORITHM,
            "signature": base64.b64encode(
                signature_bytes
            ).decode("ascii"),
            "public_key_fingerprint": self.get_public_key_fingerprint(
                public_key
            ),
        }

    def verify_report(
        self,
        report: dict,
        signature_data: dict,
        public_key_path: str,
    ) -> bool:

        if signature_data.get("algorithm") != self.ALGORITHM:
            return False

        try:
            signature_bytes = base64.b64decode(
                signature_data["signature"],
                validate=True,
            )

            public_key = self.load_public_key(public_key_path)

            fingerprint = self.get_public_key_fingerprint(public_key)

            if fingerprint != signature_data.get(
                "public_key_fingerprint"
            ):
                return False

            canonical_report = canonicalize_json(report)

            public_key.verify(
                signature_bytes,
                canonical_report,
            )

            return True

        except (
            InvalidSignature,
            ValueError,
            TypeError,
            KeyError,
            OSError,
        ):
            return False
