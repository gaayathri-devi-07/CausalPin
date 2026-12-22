
from dataclasses import dataclass

from member2.app.security.data_masking import DataMasker
from member2.app.security.prompt_injection import PromptInjectionGuard


@dataclass
class SecurityPipelineResult:
    original_text: str
    sanitized_text: str
    untrusted_text: str
    suspicious: bool
    warnings: list[str]


class SecurityPipeline:
    """
    Applies data masking and prompt injection inspection
    to external incident data before AI-agent processing.
    """

    def __init__(self):
        self.masker = DataMasker()
        self.injection_guard = PromptInjectionGuard()

    def process(self, content: str) -> SecurityPipelineResult:
        if not isinstance(content, str):
            raise TypeError("Content must be a string.")

        # Step 1: Inspect original content for suspicious instructions.
        inspection = self.injection_guard.inspect(content)

        # Step 2: Mask PII and secrets in the original content.
        sanitized = self.masker.mask_sensitive_data(content)

        # Step 3: Wrap the sanitized content as untrusted evidence.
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
