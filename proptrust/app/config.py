from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

FACTORS = (
    "water_supply", "power_backup", "cleanliness", "drainage_waterlogging",
    "noise", "security", "amenities_commute",
)
WEIGHTS = {key: 1.0 for key in FACTORS}
RUBRIC_VERSION = "1.0"
PROMPT_VERSION = "inspection-draft-v1"
TAG_THRESHOLD = 4
QUESTION_THRESHOLD = 3
TAG_RULES = {
    "good_for_families": ("security", "amenities_commute", "cleanliness"),
    "good_for_elderly": ("noise", "security", "drainage_waterlogging", "power_backup"),
    "good_for_working_professionals": ("amenities_commute", "power_backup", "water_supply"),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "proptrust"
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_minutes: int = Field(default=240, ge=1)
    demo_auth_enabled: bool = True
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-2.5-flash"
    gemini_mock: bool = True
    gemini_timeout_seconds: float = Field(default=30, gt=0)
    storage_backend: Literal["local"] = "local"
    upload_dir: Path = Path("uploads")
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3001", "http://127.0.0.1:3001"]
    min_factors_scored: int = Field(default=4, ge=1, le=7)
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1)
    max_request_bytes: int = Field(default=6 * 1024 * 1024, ge=1)
    max_image_pixels: int = 20_000_000
    public_rate_limit: str = "120/minute"
    ai_rate_limit: str = "10/minute"
    resident_rate_limit: str = "5/minute"
    min_reviews_for_summary: int = Field(default=3, ge=3)
    review_summary_batch: int = 3
    device_hash_secret: SecretStr = SecretStr("")
    overpass_url: str = "https://overpass-api.de/api/interpreter"
    external_timeout_seconds: float = 8
    nearby_radius_meters: int = 1500
    qc_gap_threshold: float = 2
    qc_min_reviews: int = 3
    memory_backend: Literal["meko", "local"] = "local"
    meko_api_key: SecretStr = SecretStr("")
    meko_datapack_id: str = ""
    meko_url: str = "https://mcp.mekodata.ai/mcp"
    meko_timeout_seconds: float = Field(default=10, gt=0)
    demo_cached_run: bool = False
    research_timeout_seconds: float = Field(default=120, gt=0)
    research_max_extra_rounds: int = Field(default=2, ge=0, le=2)
    evidence_stale_months: int = 12
    evidence_scoring_months: int = 24
    min_verified_sources: int = Field(default=2, ge=2)
    agent_max_score: int = Field(default=4, ge=1, le=4)
    reconciliation_max_gap: float = 1
    inspector_weight_default: float = Field(default=0.6, ge=0.5, le=0.75)
    inspector_weight_min: float = Field(default=0.5, ge=0.5, le=0.75)
    inspector_weight_max: float = Field(default=0.75, ge=0.5, le=0.75)
    web_search_api_key: SecretStr = SecretStr("")
    research_max_source_bytes: int = 500_000
    research_max_tool_calls: int = 12
    persistent_gap_threshold: float = 1.5
    persistent_gap_inspections: int = 3


@lru_cache
def get_settings() -> Settings:
    return Settings()
