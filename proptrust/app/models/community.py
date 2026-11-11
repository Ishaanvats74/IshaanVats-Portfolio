from typing import Any, Literal
from datetime import datetime
from pydantic import Field, field_validator
from app.models.api import FactorKey, Model


class ResidentLinkInput(Model):
    expiresInDays: int = Field(default=7, ge=1, le=30)
    maxResponses: int = Field(default=50, ge=1, le=500)


class ReviewInput(Model):
    factorRatings: dict[FactorKey, int] = Field(min_length=1, max_length=7)
    text: str = Field(default="", max_length=2000)
    language: str = Field(default="en", max_length=30)
    yearsLivingHere: float | None = Field(default=None, ge=0, le=100)

    @field_validator("factorRatings")
    @classmethod
    def ratings(cls, value):
        if any(not 1 <= rating <= 5 for rating in value.values()):
            raise ValueError("Ratings must be from 1 to 5")
        return value


class RankInput(Model):
    propertyIds: list[str] = Field(min_length=1, max_length=20)
    priorities: dict[FactorKey, float] = Field(default_factory=dict)
    explain: bool = False

    @field_validator("priorities")
    @classmethod
    def weights(cls, value):
        if any(not 0 <= weight <= 5 for weight in value.values()):
            raise ValueError("Priority weights must be from 0 to 5")
        return value


class ChatMessage(Model):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatInput(Model):
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)
    propertyIds: list[str] = Field(default_factory=list, max_length=10)


class QCResolution(Model):
    status: Literal["open", "dismissed", "actioned"]
    resolutionNote: str = Field(min_length=3, max_length=2000)


class ResidentFormOut(Model):
    propertyId: str
    title: str
    factors: list[FactorKey]
    ratingMin: int
    ratingMax: int
    expiresAt: datetime
    provenance: Literal["resident_reported"]
    privacyNote: str


class ReviewSubmissionOut(Model):
    id: str
    status: Literal["pending", "published"]
    flags: list[str]
    message: str
    provenance: Literal["resident_reported"]


class ReviewOut(Model):
    id: str
    propertyId: str
    factorRatings: dict[FactorKey, int]
    text: str
    language: str
    yearsLivingHere: float | None = None
    status: Literal["pending", "published", "hidden"]
    flags: list[str]
    createdAt: datetime
    isSample: bool
    provenance: Literal["resident_reported"]


class FactorAggregate(Model):
    count: int
    meanRating: float | None
    themes: list[str]


class ResidentAggregatesOut(Model):
    provenance: Literal["resident_reported"]
    reviewCount: int
    factors: dict[FactorKey, FactorAggregate]


class Contribution(Model):
    score: float
    weight: float
    contribution: float


class RankingItem(Model):
    propertyId: str
    score: float | None
    coverage: float
    contributions: dict[FactorKey, Contribution]
    provenance: Literal["observed"]
    scoreProvenance: Literal["code_computed"]


class RankingExplanation(Model):
    text: str
    provenance: Literal["ai_generated"]


class RankOut(Model):
    ranking: list[RankingItem]
    explanation: RankingExplanation | None


class ToolTraceOut(Model):
    tool: str
    args: dict[str, Any]
    ok: bool


class AssistantOut(Model):
    answer: str
    citations: list[dict[str, Any]]
    toolTrace: list[ToolTraceOut]
    provenance: Literal["ai_generated"]
