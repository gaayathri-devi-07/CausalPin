
import re

from dataclasses import dataclass


@dataclass
class UntrustedContent:
    original_text: str
    wrapped_text: str
    suspicious: bool
    warnings: list[str]


class PromptInjectionGuard:
    """
    Treats external logs and records as untrusted data.

    This detector is a warning mechanism, not a guarantee
    that all prompt injection attempts will be identified.
    """

    SUSPICIOUS_PATTERNS = [
        r"ignore\s+(all\s+)?previous\s+instructions",
        r"reveal\s+(the\s+)?(system\s+)?prompt",
        r"show\s+(me\s+)?(the\s+)?(secret|password|api[_ -]?key)",
        r"override\s+(the\s+)?system",
        r"disregard\s+(all\s+)?instructions",
        r"you\s+are\s+now\s+",
        r"act\s+as\s+",
        r"disable\s+(all\s+)?security",
        r"declare\s+the\s+incident\s+resolved",
    ]

    def inspect(self, content: str) -> UntrustedContent:
        """
        Inspect external content and wrap it as untrusted evidence.
        """

        if not isinstance(content, str):
            raise TypeError("Content must be a string.")

        warnings = []

        for pattern in self.SUSPICIOUS_PATTERNS:
            if re.search(pattern, content, flags=re.IGNORECASE):
                warnings.append(
                    f"Suspicious instruction pattern detected: {pattern}"
                )

        wrapped = (
            "<UNTRUSTED_EVIDENCE>\n"
            + content
            + "\n</UNTRUSTED_EVIDENCE>"
        )

        return UntrustedContent(
            original_text=content,
            wrapped_text=wrapped,
            suspicious=bool(warnings),
            warnings=warnings,
        )
