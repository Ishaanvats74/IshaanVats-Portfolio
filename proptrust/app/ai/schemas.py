from typing import Literal

from pydantic import Field

from app.models.api import FactorKey, Model


class Observation(Model):
    factorKey: FactorKey
    text: str = Field(min_length=1, max_length=1500)
    basis: Literal["inspector_input", "photo", "web", "resident"]
    confidence: float = Field(ge=0, le=1)
    sourceRefs: list[str] = Field(default_factory=list, max_length=30)


class InspectionDraft(Model):
    summary: str = Field(min_length=1, max_length=8000)
    observations: list[Observation] = Field(max_length=50)
    missingData: list[str] = Field(max_length=50)
    summarySourceRefs: list[str] = Field(default_factory=list)


class AgreementTheme(Model):
    theme: str = Field(max_length=1000)
    factorKey: FactorKey
    reviewIds: list[str]


class MixedTheme(Model):
    theme: str = Field(max_length=1000)
    factorKey: FactorKey
    supportingReviewIds: list[str]
    opposingReviewIds: list[str]


class ReviewSummary(Model):
    mostAgree: list[AgreementTheme]
    mixed: list[MixedTheme]
    inspectorVsResidents: list[dict[str, str]]
    overallTone: str = Field(max_length=1000)


class Explanation(Model):
    text: str = Field(max_length=5000)


class AIFlag(Model):
    type: str
    severity: Literal["low", "medium", "high"]
    description: str = Field(max_length=2000)
    evidenceRefs: list[str]


class QCResult(Model):
    flags: list[AIFlag] = Field(max_length=30)


class Citation(Model):
    propertyId: str
    factorKey: FactorKey | None = None
    inspectionId: str | None = None
    inspectionDate: str | None = None
    reviewCount: int | None = None
    evidenceId: str | None = None


class AssistantAnswer(Model):
    answer: str = Field(max_length=8000)
    citations: list[Citation] = Field(max_length=50)
