from datetime import datetime
from enum import Enum
from typing import Any, Generic, Literal, TypeVar

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class FactorKey(str, Enum):
    water_supply = "water_supply"
    power_backup = "power_backup"
    cleanliness = "cleanliness"
    drainage_waterlogging = "drainage_waterlogging"
    noise = "noise"
    security = "security"
    amenities_commute = "amenities_commute"


class Factor(Model):
    value: str | float | None = None
    unit: str = Field(default="", max_length=80)
    source: Literal["observed", "resident_reported", "mixed"]
    residentCount: int = Field(default=0, ge=0)
    note: str = Field(default="", max_length=2000)
    score: float | None = Field(default=None, ge=0, le=5)
    mediaIds: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def count_required(self):
        if self.source in ("resident_reported", "mixed") and self.residentCount < 1:
            raise ValueError("residentCount must be positive for resident-reported evidence")
        return self


class Login(Model):
    userId: str = Field(min_length=1, max_length=80)


class UserOut(Model):
    id: str
    name: str
    role: Literal["admin", "inspector", "buyer"]
    isSample: bool


class TokenOut(Model):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class PropertyCreate(Model):
    title: str = Field(min_length=1, max_length=150)
    address: str = Field(min_length=1, max_length=300)
    locality: str = Field(min_length=1, max_length=100)
    city: str = Field(min_length=1, max_length=100)
    type: Literal["apartment", "villa", "house", "plot"] = "apartment"
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def coordinates(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be supplied together")
        return self


class RequestCreate(Model):
    targetDate: AwareDatetime | None = None


class Assignment(Model):
    inspectorId: str
    targetDate: AwareDatetime


class InspectionCreate(Model):
    requestId: str


class InspectionEdit(Model):
    version: int = Field(ge=1, description="Optimistic concurrency version from the last GET")
    factors: dict[FactorKey, Factor] | None = None
    visitedAt: AwareDatetime | None = None
    timeOfDay: Literal["morning", "afternoon", "evening", "night"] | None = None
    season: Literal["winter", "summer", "monsoon", "post_monsoon"] | None = None
    inspectorApproved: bool = False
    finalSummary: str | None = Field(default=None, min_length=1, max_length=8000)
    questionsForSeller: list[str] | None = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def no_null_updates(self):
        for name in self.model_fields_set - {"inspectorApproved"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null when supplied")
        return self


class FinalInput(Model):
    version: int = Field(ge=1)
    finalSummary: str = Field(min_length=1, max_length=8000)
    questionsForSeller: list[str] | None = Field(default=None, max_length=30)
    confirmedObservationIds: list[str] = Field(default_factory=list, max_length=100)
    aiDraftReviewed: bool = Field(default=False, description="Confirms all AI observations were reviewed; omitted IDs are removed")


class PublishInput(Model):
    inspectorApproved: bool = False
    agentEvidenceUnavailableAcknowledged: bool = False


class RequestOut(Model):
    id: str
    propertyId: str
    requestedBy: str
    status: Literal["pending", "assigned", "completed", "cancelled"]
    assignedInspectorId: str | None
    targetDate: datetime | None
    createdAt: datetime
    isSample: bool
    researchRunId: str | None = None
    propertyTitle: str | None = None
    propertyAddress: str | None = None


class ObservationOut(Model):
    id: str
    factorKey: FactorKey
    text: str
    basis: Literal["inspector_input", "photo", "web", "resident"]
    confidence: float = Field(ge=0, le=1)
    provenance: Literal["ai_generated"]
    label: str
    sourceRefs: list[str] = Field(default_factory=list)


class DraftOut(Model):
    summary: str
    observations: list[ObservationOut]
    missingData: list[str]
    model: str
    promptVersion: str
    generatedAt: datetime
    provenance: Literal["ai_generated"]
    status: Literal["draft"]
    summarySourceRefs: list[str] = Field(default_factory=list)


class TagReason(Model):
    factorKey: FactorKey
    score: float
    threshold: float
    source: Literal["observed", "resident_reported", "mixed"]


class BestForTag(Model):
    tag: str
    provenance: Literal["observed"]
    reasons: list[TagReason]


class InspectionOut(Model):
    id: str
    propertyId: str
    requestId: str
    inspectorId: str
    visitedAt: datetime | None
    timeOfDay: str | None
    season: str | None
    factors: dict[FactorKey, Factor]
    missingFactors: list[str]
    overallScore: float | None
    coverage: float
    bestForTags: list[BestForTag]
    questionsForSeller: list[str] | None
    aiDraft: DraftOut | None
    aiDraftReviewed: bool
    confirmedObservationIds: list[str]
    inspectorApproved: bool
    finalSummary: str
    finalSummaryProvenance: Literal["observed", "ai_generated"] = "observed"
    status: Literal["draft", "published"]
    publishedAt: datetime | None
    version: int
    revisions: list[dict[str, Any]]
    lastEditedAt: datetime
    isSample: bool
    provenance: Literal["observed"] = "observed"
    researchRunId: str | None = None
    scoresSubmitted: bool = False
    reconciliation: list[dict[str, Any]] = Field(default_factory=list)
    confidenceBand: dict[str, Any] | None = None
    agentEvidenceUnavailableAcknowledged: bool = False
    propertyContext: dict[str, str] | None = None
    scoreProvenance: Literal["code_computed"] = "code_computed"
    scoreTracks: list[str] = Field(default_factory=lambda: ["observed", "web_researched"])


class PropertyOut(Model):
    id: str
    title: str
    address: str
    locality: str
    city: str
    type: str
    lat: float | None
    lng: float | None
    status: Literal["unverified", "verified"]
    createdBy: str
    isSample: bool
    nearby: dict[str, Any]
    latestInspectionId: str | None
    overallScore: float | None
    bestForTags: list[BestForTag]
    reviewCount: int
    createdAt: datetime
    provenance: Literal["observed"] = "observed"


class PropertyDetail(Model):
    property: PropertyOut
    latestInspection: InspectionOut | None
    inspectorScore: float | None
    residentRatings: dict[str, Any]
    reviewSummary: dict[str, Any]
    questionsForSeller: list[str]
    factorViews: dict[str, Any] = Field(default_factory=dict)
    confidenceBand: dict[str, Any] | None = None
    coverageBreakdown: dict[str, float] = Field(default_factory=dict)


class MediaOut(Model):
    id: str
    inspectionId: str
    factorKey: FactorKey
    path: str
    sha256: str
    takenAt: datetime
    contentType: str
    geotag: dict[str, float] | None
    isSample: bool
    provenance: Literal["observed"] = "observed"


Item = TypeVar("Item")


class Page(Model, Generic[Item]):
    items: list[Item]
    page: int
    pageSize: int
    total: int


class ErrorDetail(Model):
    code: str
    message: str


class ErrorOut(Model):
    error: ErrorDetail
