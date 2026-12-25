from __future__ import annotations

import os
from pydantic import BaseModel, Field


class RemediationProposal(BaseModel):
    proposed_diff_text: str = ""
    risks: list[str] = Field(default_factory=list)
    blast_radius: str = "none"
    validation_queries: list[str] = Field(default_factory=list)
    rollback_steps: list[str] = Field(default_factory=list)
    regulatory_notices: list[str] = Field(default_factory=list)
    requires_human_approval: bool = True


class ApprovalPackage(BaseModel):
    enabled: bool = False
    proposals: list[RemediationProposal] = Field(default_factory=list)


def level2_package() -> ApprovalPackage:
    enabled = os.getenv("ENABLE_LEVEL2_PROPOSALS", "false").lower() == "true"
    return ApprovalPackage(enabled=enabled, proposals=[])
