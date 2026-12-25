
from dataclasses import dataclass

from backend.verification.app.config import settings
from backend.verification.app.security.data_masking import DataMasker
from backend.verification.app.security.prompt_injection import PromptInjectionGuard


@dataclass
class SecurityPipelineResult:
    # Internal traceability only. Never send this field to AI agents.
    original_text: str

    # Sanitized content safe for AI-facing processing.
    sanitized_text: str

    # Sanitized content wrapped as untrusted evidence.
    untrusted_text: str

    suspicious: bool
    warnings: list[str]

    @property
    def ai_input(self) -> str:
        """Return only sanitized, untrusted evidence for AI processing."""
        return self.untrusted_text


class SecurityPipeline:
    """
    Applies data masking and prompt injection inspection
    to external incident data before AI-agent processing.
    """

    def __init__(self):
        self.masker = DataMasker(
            persistent_key=settings.CAUSALPIN_MASKING_KEY
        )
        self.injection_guard = PromptInjectionGuard()

    def process(self, content: str) -> SecurityPipelineResult:
        if not isinstance(content, str):
            raise TypeError("Content must be a string.")

        # Step 1: Inspect original content for suspicious instructions.
        inspection = self.injection_guard.inspect(content)

        # Step 2: Mask PII and secrets.
        sanitized = self.masker.mask_sensitive_data(content)

        # Step 3: Wrap only sanitized content as untrusted evidence.
        wrapped = (
            "<UNTRUSTED_EVIDENCE>\n"
            + sanitized
            + "\n</UNTRUSTED_EVIDENCE>"
        )

        return SecurityPipelineResult(
            original_text=content,
            sanitized_text=sanitized,
            untrusted_text=wrapped,
            suspicious=inspection.suspicious,
            warnings=inspection.warnings,
        )
