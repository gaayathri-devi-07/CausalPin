
import hashlib
import hmac
import re

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider


class DataMasker:
    """
    Detects and masks personally identifiable information
    and secrets before incident data is sent to AI agents.

    When a persistent key is configured, identifiers remain
    stable across masking operations and application restarts.
    """

    def __init__(self, persistent_key=None):
        if persistent_key is not None:
            if not isinstance(persistent_key, str):
                raise TypeError("Masking key must be a string.")

            if len(persistent_key) < 32:
                raise ValueError(
                    "Persistent masking key must contain at least 32 characters."
                )

            self.persistent_key = persistent_key.encode("utf-8")
        else:
            self.persistent_key = None

        configuration = {
            "nlp_engine_name": "spacy",
            "models": [
                {
                    "lang_code": "en",
                    "model_name": "en_core_web_sm",
                }
            ],
        }

        provider = NlpEngineProvider(
            nlp_configuration=configuration
        )

        nlp_engine = provider.create_engine()

        self.analyzer = AnalyzerEngine(
            nlp_engine=nlp_engine,
            supported_languages=["en"],
        )

    def _get_identifier(self, value, category, identifiers):
        normalized_value = value.casefold()

        # Persistent identifiers use keyed HMAC.
        # Raw sensitive values are never stored in a persistent mapping.
        if self.persistent_key is not None:
            message = (
                f"{category}:{normalized_value}"
            ).encode("utf-8")

            digest = hmac.new(
                self.persistent_key,
                message,
                hashlib.sha256,
            ).hexdigest()[:20]

            return f"[{category}_{digest}]"

        # Default behavior preserves existing local numbering.
        key = (category, normalized_value)

        if key not in identifiers:
            number = sum(
                1
                for existing_category, _ in identifiers
                if existing_category == category
            ) + 1

            identifiers[key] = f"[{category}_{number}]"

        return identifiers[key]

    def mask_secrets(self, text, _identifiers=None):
        if not isinstance(text, str):
            raise TypeError("Input must be a string.")

        if not text:
            return text

        identifiers = (
            _identifiers if _identifiers is not None else {}
        )

        def replace_secret(match):
            token = self._get_identifier(
                match.group(2), "SECRET", identifiers
            )
            return f"{match.group(1)}={token}"

        masked_text = re.sub(
            r"""(?i)\b(api[_-]?key|access[_-]?token|secret[_-]?key)\b\s*[:=]\s*['"]?([^'"\s,;]+)""",
            replace_secret,
            text,
        )

        def replace_password(match):
            token = self._get_identifier(
                match.group(2), "PASSWORD", identifiers
            )
            return f"{match.group(1)}={token}"

        masked_text = re.sub(
            r"""(?i)\b(password|passwd|pwd)\b\s*[:=]\s*['"]?([^'"\s,;]+)""",
            replace_password,
            masked_text,
        )

        def replace_api_key(match):
            return self._get_identifier(
                match.group(0), "SECRET", identifiers
            )

        masked_text = re.sub(
            r"\bsk-[A-Za-z0-9_-]{10,}\b",
            replace_api_key,
            masked_text,
        )

        def replace_bearer(match):
            token = self._get_identifier(
                match.group(1), "TOKEN", identifiers
            )
            return f"Bearer {token}"

        masked_text = re.sub(
            r"(?i)\bBearer\s+([A-Za-z0-9._~+/=-]+)",
            replace_bearer,
            masked_text,
        )

        return masked_text

    def mask_pii(self, text, _identifiers=None):
        if not isinstance(text, str):
            raise TypeError("Input must be a string.")

        if not text:
            return text

        identifiers = (
            _identifiers if _identifiers is not None else {}
        )

        def replace_email(match):
            return self._get_identifier(
                match.group(0), "EMAIL", identifiers
            )

        masked_text = re.sub(
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
            replace_email,
            text,
        )

        def replace_phone(match):
            return self._get_identifier(
                match.group(0), "PHONE", identifiers
            )

        masked_text = re.sub(
            r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)",
            replace_phone,
            masked_text,
        )

        results = self.analyzer.analyze(
            text=masked_text,
            language="en",
            entities=["IP_ADDRESS"],
        )

        for result in sorted(
            results,
            key=lambda item: item.start,
            reverse=True,
        ):
            original_value = masked_text[
                result.start:result.end
            ]

            replacement = self._get_identifier(
                original_value,
                "IP",
                identifiers,
            )

            masked_text = (
                masked_text[:result.start]
                + replacement
                + masked_text[result.end:]
            )

        return masked_text

    def mask_sensitive_data(self, text):
        if not isinstance(text, str):
            raise TypeError("Input must be a string.")

        identifiers = {}

        masked_text = self.mask_secrets(
            text, identifiers
        )

        masked_text = self.mask_pii(
            masked_text, identifiers
        )

        return masked_text
