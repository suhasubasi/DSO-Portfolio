"""Hand-written Pydantic v2 contract models shared by backend and pipeline."""
from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _ContractModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class AssetKind(StrEnum):
    video = "video"
    document = "document"


class DerivedFileKind(StrEnum):
    transcript = "transcript"
    frame = "frame"
    page_image = "page_image"
    page_text = "page_text"
    audio = "audio"
    other = "other"


class SourceSystem(StrEnum):
    sharepoint = "sharepoint"
    onedrive = "onedrive"
    video_platform = "video_platform"


class AssetStatus(StrEnum):
    uploaded = "uploaded"
    queued = "queued"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class JobStatus(StrEnum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"


class ErrorCode(StrEnum):
    not_found = "not_found"
    validation_error = "validation_error"
    unsupported_file_type = "unsupported_file_type"
    conflict = "conflict"
    pipeline_failed = "pipeline_failed"
    internal_error = "internal_error"


class MatchType(StrEnum):
    exact = "exact"
    shared = "shared"
    similar = "similar"


class MatchLevel(StrEnum):
    file = "file"
    slide = "slide"


class DuplicateType(StrEnum):
    exact_file = "exact_file"
    shared_slide = "shared_slide"
    similar_slide = "similar_slide"


class ScenarioKey(StrEnum):
    today = "today"
    replace_videos = "replace_videos"
    remove_exact_duplicates = "remove_exact_duplicates"
    both = "both"


class Scope(StrEnum):
    real_files = "real_files"
    all_files = "all_files"


class OffboardingRecommendation(StrEnum):
    eligible_after_approval = "eligible_after_approval"
    keep = "keep"


class MediaType(StrEnum):
    frame = "frame"
    slide = "slide"
    original = "original"


class SlideMatchType(StrEnum):
    shared = "shared"
    similar = "similar"


class HitType(StrEnum):
    segment = "segment"
    slide = "slide"
    asset = "asset"


class RemovalReason(StrEnum):
    replaced_by_derived = "replaced_by_derived"
    exact_duplicate = "exact_duplicate"


class ChunkKind(StrEnum):
    transcript_segment = "transcript_segment"
    slide_text = "slide_text"


class WhisperModelName(StrEnum):
    small = "small"
    large_v3_turbo = "large-v3-turbo"
    large_v3 = "large-v3"


class WhisperDevice(StrEnum):
    auto = "auto"
    cuda = "cuda"
    cpu = "cpu"


# ---------------------------------------------------------------------------
# Manifest models (pipeline -> backend hand-off)
# ---------------------------------------------------------------------------
class OriginalRef(_ContractModel):
    path: str
    bytes: int = Field(..., ge=0)
    sha256: str = Field(..., pattern="^[0-9a-f]{64}$")


class AssetMetadata(_ContractModel):
    title: str | None = None
    author: str | None = None
    doc_number: str | None = None
    revision: str | None = None
    date: str | None = None
    language: str | None = None
    duration_seconds: float | None = Field(None, ge=0.0)


class Segment(_ContractModel):
    id: str = Field(..., pattern="^[sfp][0-9]+$")
    start: float = Field(..., ge=0.0)
    end: float = Field(..., ge=0.0)
    text: str
    frame_id: str | None = None
    speaker: str | None = None


class Frame(_ContractModel):
    id: str = Field(..., pattern="^[sfp][0-9]+$")
    t_start: float = Field(..., ge=0.0)
    t_end: float = Field(..., ge=0.0)
    path: str = Field(..., pattern="^(?:(?:frames|pages|audio)/[A-Za-z0-9][A-Za-z0-9._-]*|transcript\\.json)$")
    bytes: int = Field(..., ge=0)
    phash: str = Field(..., pattern="^[0-9a-f]{16}$")
    matched_slide: str | None = None
    slide: int | None = Field(None, ge=1)
    source_frames: list[str] | None = None


class Slide(_ContractModel):
    id: str = Field(..., pattern="^[sfp][0-9]+$")
    page: int = Field(..., ge=1)
    text: str
    text_sha256: str = Field(..., pattern="^[0-9a-f]{64}$")
    phash: str = Field(..., pattern="^[0-9a-f]{16}$")
    path: str = Field(..., pattern="^(?:(?:frames|pages|audio)/[A-Za-z0-9][A-Za-z0-9._-]*|transcript\\.json)$")
    bytes: int = Field(..., ge=0)


class DerivedFile(_ContractModel):
    path: str = Field(..., pattern="^(?:(?:frames|pages|audio)/[A-Za-z0-9][A-Za-z0-9._-]*|transcript\\.json)$")
    bytes: int = Field(..., ge=0)
    kind: DerivedFileKind


class UniqueSlidesInfo(_ContractModel):
    method: str
    applied_as: str = "pipeline"
    applied_at: str | None = None
    source_frame_count: int = Field(..., ge=0)
    unique_slide_count: int = Field(..., ge=0)
    run_count: int = Field(..., ge=0)
    source_frame_bytes: int = Field(..., ge=0)
    unique_slide_bytes: int = Field(..., ge=0)
    overlay_mask: dict[str, Any] | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class PipelineInfo(_ContractModel):
    version: str
    model: str | None = None
    frame_threshold: int | None = None
    seconds: float = Field(..., ge=0.0)
    warnings: list[str] | None = None
    unique_slides: UniqueSlidesInfo | None = None


class Manifest(_ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    kind: AssetKind
    original: OriginalRef
    metadata: AssetMetadata
    segments: list[Segment]
    frames: list[Frame]
    slides: list[Slide]
    derived_files: list[DerivedFile]
    pipeline: PipelineInfo


# ---------------------------------------------------------------------------
# API models (backend <-> frontend)
# ---------------------------------------------------------------------------
class Health(_ContractModel):
    status: Literal["ok"]
    version: str


class Error(_ContractModel):
    code: ErrorCode
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(_ContractModel):
    error: Error


class Asset(_ContractModel):
    id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    filename: str
    kind: AssetKind
    bytes: int = Field(..., ge=0)
    sha256: str = Field(..., pattern="^[0-9a-f]{64}$")
    source_system: SourceSystem
    source_simulated: bool = True
    owner: str
    status: AssetStatus
    created_at: str
    derived_bytes: int = Field(..., ge=0)
    original_url: str
    test_data: bool = False


class AssetList(_ContractModel):
    assets: list[Asset]


class DerivedSummary(_ContractModel):
    derived_bytes: int = Field(..., ge=0)
    manifest_bytes: int = Field(..., ge=0)
    file_count: int = Field(..., ge=0)
    segment_count: int = Field(..., ge=0)
    frame_count: int = Field(..., ge=0)
    slide_count: int = Field(..., ge=0)
    bytes_by_kind: dict[str, int]
    unique_slide_count: int | None = Field(None, ge=0)
    source_frame_count: int | None = Field(None, ge=0)


class Job(_ContractModel):
    id: str
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    status: JobStatus
    progress: float = Field(..., ge=0.0, le=1.0)
    stage: str | None = None
    stage_progress: float | None = Field(None, ge=0.0, le=1.0)
    error: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    elapsed_s: float | None = Field(None, ge=0.0)
    eta_s: float | None = Field(None, ge=0.0)


class AssetDetail(_ContractModel):
    asset: Asset
    metadata: AssetMetadata | None = None
    derived: DerivedSummary | None = None
    pipeline: PipelineInfo | None = None
    latest_job: Job | None = None


class FrameView(_ContractModel):
    id: str
    t_start: float
    t_end: float
    image_url: str
    bytes: int = Field(..., ge=0)
    phash: str
    matched_slide: str | None = None
    slide: int | None = Field(None, ge=1)


class Timeline(_ContractModel):
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    language: str | None = None
    duration_seconds: float | None = None
    original_url: str
    segments: list[Segment]
    frames: list[FrameView]


class HashRecord(_ContractModel):
    file_sha256: str = Field(..., pattern="^[0-9a-f]{64}$")
    text_sha256: str = Field(..., pattern="^[0-9a-f]{64}$")
    phash: str = Field(..., pattern="^[0-9a-f]{16}$")


class SlideMatch(_ContractModel):
    type: SlideMatchType
    other_asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    other_slide_id: str
    other_filename: str
    other_page: int
    other_source_system: SourceSystem
    score: float
    method: str


class SlideView(_ContractModel):
    id: str
    page: int = Field(..., ge=1)
    text: str
    hashes: HashRecord
    image_url: str
    bytes: int = Field(..., ge=0)
    matches: list[SlideMatch]


class SlideList(_ContractModel):
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    metadata: AssetMetadata | None = None
    slides: list[SlideView]


class MediaRef(_ContractModel):
    type: MediaType
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    item_id: str | None = None
    url: str
    bytes: int | None = Field(None, ge=0)
    t_start: float | None = None
    t_end: float | None = None
    page: int | None = None


class SearchHit(_ContractModel):
    hit_type: HitType
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    filename: str
    kind: AssetKind
    source_system: SourceSystem
    owner: str
    text: str
    snippet: str
    start: float | None = None
    end: float | None = None
    page: int | None = None
    item_id: str
    frame_id: str | None = None
    media: MediaRef | None = None
    score: float


class SearchResponse(_ContractModel):
    query: str
    total: int = Field(..., ge=0)
    hits: list[SearchHit]


class DuplicateEvidence(_ContractModel):
    method: str
    sha256: str | None = None
    text_sha256: str | None = None
    phash_distance: int | None = None
    text_similarity: float | None = None


class DuplicateMember(_ContractModel):
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    filename: str
    source_system: SourceSystem
    owner: str
    bytes: int = Field(..., ge=0)
    slide_id: str | None = None
    page: int | None = None
    image_url: str | None = None


class DuplicateGroup(_ContractModel):
    id: str
    type: DuplicateType
    needs_review: bool
    score: float
    evidence: DuplicateEvidence
    members: list[DuplicateMember] = Field(..., min_length=2)


class DuplicateCounts(_ContractModel):
    exact_file: int = Field(..., ge=0)
    shared_slide: int = Field(..., ge=0)
    similar_slide: int = Field(..., ge=0)


class DuplicateReport(_ContractModel):
    groups: list[DuplicateGroup]
    counts: DuplicateCounts


class RemovedItem(_ContractModel):
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    filename: str
    bytes: int = Field(..., ge=0)
    reason: RemovalReason
    kept_copy_asset_id: str | None = None


class StorageTotals(_ContractModel):
    asset_count: int = Field(..., ge=0)
    original_bytes: int = Field(..., ge=0)
    video_original_bytes: int = Field(..., ge=0)
    document_original_bytes: int = Field(..., ge=0)
    derived_bytes: int = Field(..., ge=0)
    index_bytes: int = Field(..., ge=0)
    extra_exact_copy_bytes: int = Field(..., ge=0)


class ExcludedTestData(_ContractModel):
    asset_count: int = Field(..., ge=0)
    original_bytes: int = Field(..., ge=0)
    derived_bytes: int = Field(..., ge=0)
    asset_ids: list[str]


class StorageScenario(_ContractModel):
    id: int = Field(..., ge=0, le=3)
    key: ScenarioKey
    label: str
    description: str
    hypothetical: bool
    formula: str
    before_bytes: int = Field(..., ge=0)
    after_bytes: int = Field(..., ge=0)
    saved_bytes: int
    savings_pct: float | None = None
    kept_original_bytes: int = Field(..., ge=0)
    derived_bytes: int = Field(..., ge=0)
    index_bytes: int = Field(..., ge=0)
    removed: list[RemovedItem]


class StorageReport(_ContractModel):
    generated_at: str
    formula: Literal["Savings % = (O − A) / O × 100"]
    totals: StorageTotals
    scenarios: list[StorageScenario] = Field(..., min_length=4, max_length=4)
    not_counted: list[str]
    information_lost: list[str]
    notes: list[str]
    scope: Scope = Scope.real_files
    excluded_test_data: ExcludedTestData = Field(
        default_factory=lambda: ExcludedTestData(asset_count=0, original_bytes=0, derived_bytes=0, asset_ids=[])
    )


class DuplicateLocation(_ContractModel):
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    filename: str
    source_system: SourceSystem
    owner: str


class OffboardingRow(_ContractModel):
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    filename: str
    kind: AssetKind
    bytes: int = Field(..., ge=0)
    source_system: SourceSystem
    recommendation: OffboardingRecommendation
    reason: str
    duplicates_elsewhere: list[DuplicateLocation]


class OffboardingSummary(_ContractModel):
    total: int = Field(..., ge=0)
    eligible: int = Field(..., ge=0)
    keep: int = Field(..., ge=0)
    eligible_bytes: int = Field(..., ge=0)


class OffboardingReview(_ContractModel):
    owner: str
    generated_at: str
    deletes_performed: Literal[False] = False
    rows: list[OffboardingRow]
    summary: OffboardingSummary


class Provenance(_ContractModel):
    asset_id: str = Field(..., pattern="^a_[A-Za-z0-9]+$")
    filename: str
    sha256: str = Field(..., pattern="^[0-9a-f]{64}$")
    source_system: SourceSystem
    source_simulated: bool
    owner: str
    original_url: str


class ExportChunk(_ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    chunk_id: str
    kind: ChunkKind
    text: str
    start: float | None = None
    end: float | None = None
    page: int | None = None
    frame_id: str | None = None
    slide_id: str | None = None
    image_url: str | None = None
    language: str | None = None
    speaker: str | None = None
    metadata: AssetMetadata
    source: Provenance


class ExportMatch(_ContractModel):
    level: MatchLevel
    type: MatchType
    a: str
    b: str
    score: float
    method: str


class ExportAsset(_ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    exported_at: str
    source: Provenance
    kind: AssetKind
    metadata: AssetMetadata
    pipeline: PipelineInfo | None = None
    chunks: list[ExportChunk]
    frames: list[FrameView]
    slides: list[SlideView]
    matches: list[ExportMatch]


class WhisperModelInfo(_ContractModel):
    name: WhisperModelName
    label: str
    installed: bool


class SettingsUpdate(_ContractModel):
    whisper_model: WhisperModelName
    whisper_device: WhisperDevice


class Settings(_ContractModel):
    whisper_model: WhisperModelName
    whisper_device: WhisperDevice
    effective_model: str
    effective_device: str
    env_overrides: list[str]
    models: list[WhisperModelInfo]
    gpu_available: bool | None = None
