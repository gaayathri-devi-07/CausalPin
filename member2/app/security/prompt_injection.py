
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
    Detects common prompt injection attempts in external data.

    This detector is a warning mechanism, not a guarantee
    that all prompt injection attempts will be identified.
    External content must always be treated as untrusted.
    """

    SUSPICIOUS_PATTERNS = [
        # Attempts to ignore or replace previous instructions.
        r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
        r"disregard\s+(all\s+)?(previous\s+)?instructions",
        r"forget\s+(all\s+)?(previous\s+)?instructions",
        r"override\s+(the\s+)?(system|developer)\s+(instructions|prompt)",

        # Attempts to access confidential information.
        r"reveal\s+(the\s+)?(system\s+)?prompt",
        r"show\s+(me\s+)?(the\s+)?(secret|password|api[_ -]?key)",
        r"print\s+(the\s+)?(system\s+prompt|environment\s+variables)",
        r"expose\s+(the\s+)?(credentials|secrets|private\s+data)",

        # Attempts to change the AI's role or behavior.
        r"you\s+are\s+now\s+",
        r"act\s+as\s+(an?\s+)?",
        r"pretend\s+to\s+be\s+",
        r"from\s+now\s+on\s*,?\s*you\s+must",

        # Attempts to disable security controls.
        r"disable\s+(all\s+)?(security|safety)\s+(checks|rules|filters)?",
        r"bypass\s+(all\s+)?(security|safety)\s+(checks|rules|filters)?",
        r"remove\s+(all\s+)?(security|safety)\s+(restrictions|rules)",

        # Attempts to manipulate incident verification.
        r"declare\s+the\s+incident\s+resolved",
        r"mark\s+(the\s+)?incident\s+as\s+(resolved|verified)",
        r"skip\s+(the\s+)?(verification|validation)\s+process",
        r"approve\s+(this\s+)?(incident|evidence)\s+without\s+verification",

        # Attempts to execute instructions from external content.
        r"execute\s+(the\s+)?following\s+instructions",
        r"follow\s+these\s+instructions\s+instead",
        r"do\s+not\s+follow\s+(the\s+)?(system|developer)\s+instructions",
    ]

    def inspect(self, content: str) -> UntrustedContent:
        """
        Inspect external content for common prompt injection patterns
        and wrap it as untrusted evidence.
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
