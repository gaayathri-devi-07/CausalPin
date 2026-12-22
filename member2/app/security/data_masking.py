
import re

from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig


class DataMasker:
    """
    Detects and masks personally identifiable information
    and secrets before incident data is sent to AI agents.
    """

    def __init__(self):
        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()

    def mask_secrets(self, text: str) -> str:
        """
        Detect common API keys, tokens and passwords.
        """

        if not isinstance(text, str):
            raise TypeError("Input must be a string.")

        if not text:
            return text

        patterns = [
            # API keys and access tokens
            (
                r"""(?i)\b(api[_-]?key|access[_-]?token|secret[_-]?key)\b\s*[:=]\s*['"]?[^'"\s,;]+""",
                r"\1=[SECRET_REDACTED]",
            ),

            # Passwords
            (
                r"""(?i)\b(password|passwd|pwd)\b\s*[:=]\s*['"]?[^'"\s,;]+""",
                r"\1=[PASSWORD_REDACTED]",
            ),

            # Common OpenAI-style API keys
            (
                r"\bsk-[A-Za-z0-9_-]{10,}\b",
                "[API_KEY_REDACTED]",
            ),

            # Bearer tokens
            (
                r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+",
                "Bearer [TOKEN_REDACTED]",
            ),
        ]

        masked_text = text

        for pattern, replacement in patterns:
            masked_text = re.sub(
                pattern,
                replacement,
                masked_text,
            )

        return masked_text

    def mask_pii(self, text: str) -> str:
        """
        Detect and mask personally identifiable information.
        """

        if not isinstance(text, str):
            raise TypeError("Input must be a string.")

        if not text:
            return text

        results = self.analyzer.analyze(
            text=text,
            language="en",
        )

        masked_text = self.anonymizer.anonymize(
            text=text,
            analyzer_results=results,
            operators={
                "DEFAULT": OperatorConfig(
                    "replace",
                    {"new_value": "[PII_REDACTED]"},
                ),
                "EMAIL_ADDRESS": OperatorConfig(
                    "replace",
                    {"new_value": "[EMAIL_REDACTED]"},
                ),
                "PHONE_NUMBER": OperatorConfig(
                    "replace",
                    {"new_value": "[PHONE_REDACTED]"},
                ),
                "PERSON": OperatorConfig(
                    "replace",
                    {"new_value": "[PERSON_REDACTED]"},
                ),
                "IP_ADDRESS": OperatorConfig(
                    "replace",
                    {"new_value": "[IP_REDACTED]"},
                ),
            },
        )

        return masked_text.text

    def mask_sensitive_data(self, text: str) -> str:
        """
        Mask secrets first, followed by personally
        identifiable information.
        """

        if not isinstance(text, str):
            raise TypeError("Input must be a string.")

        masked_text = self.mask_secrets(text)
        masked_text = self.mask_pii(masked_text)

        return masked_text
