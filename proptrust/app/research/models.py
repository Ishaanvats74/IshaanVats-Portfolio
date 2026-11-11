from datetime import datetime
from typing import Literal
from pydantic import AwareDatetime, Field, HttpUrl, field_validator
from app.models.api import FactorKey, Model


class EvidenceItem(Model):
    id: str = Field(min_length=1)
    runId: str
    propertyId: str
    factor: FactorKey | Literal["other"]
    claim: str = Field(min_length=1, max_length=3000)
    sourceType: Literal["web", "osm", "open_data", "listing"]
    sourceUrl: HttpUrl
    retrievedAt: AwareDatetime
    publishedAt: AwareDatetime | None = None
    confidence: Literal["low", "med", "high"] = "low"
    agent: str = "Researcher"
    status: Literal["unverified", "verified", "rejected"] = "unverified"
    criticNote: str = ""
    outcome: Literal["found", "not_found"] = "found"
    sourceText: str = Field(default="", max_length=30000)
    sourceQuote: str = Field(default="", max_length=3000)
    contentHash: str = ""
    signal: Literal["severe_issues", "frequent_issues", "some_gaps", "reliable", "unknown"] = "unknown"
    isSample: bool = False
    provenance: Literal["web_researched"] = "web_researched"

    @field_validator("sourceUrl")
    @classmethod
    def https_only(cls, value):
        if value.scheme != "https" or value.username or value.password:
            raise ValueError("Evidence must cite a public HTTPS source")
        return value


class ExtractedClaim(Model):
    factor: FactorKey | Literal["other"]
    claim: str = Field(max_length=3000)
    sourceUrl: str
    quote: str = Field(max_length=3000)
    signal: Literal["severe_issues", "frequent_issues", "some_gaps", "reliable", "unknown"]
    publishedAt: datetime | None = None


class ResearchExtraction(Model):
    claims: list[ExtractedClaim] = Field(max_length=20)


class CriticDecision(Model):
    evidenceId: str
    supported: bool
    entityMatches: bool
    note: str = Field(max_length=1500)


class CriticOutput(Model):
    decisions: list[CriticDecision] = Field(max_length=30)
    gaps: list[FactorKey]


class EntityCandidate(Model):
    id: str
    name: str
    address: str
    sourceUrl: str
    lat: float | None = None
    lng: float | None = None


class EntityResult(Model):
    candidates: list[EntityCandidate] = Field(max_length=10)
    confirmedCandidateId: str | None = None
    reasoning: str


class Plan(Model):
    factors: list[FactorKey]
    note: str


class EntityConfirmation(Model):
    candidateId: str


class ResolveFactor(Model):
    factor: FactorKey
    finalScore: float = Field(ge=0, le=5)
    note: str = Field(min_length=5, max_length=2000)
