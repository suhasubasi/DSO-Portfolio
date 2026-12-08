/* Shared TypeScript API contract types matching contracts/python/dso_contracts/models.py. */

export type AssetKind = "video" | "document";
export type SourceSystem = "sharepoint" | "onedrive" | "video_platform";
export type AssetStatus = "uploaded" | "queued" | "processing" | "ready" | "failed";
export type JobStatus = "queued" | "running" | "done" | "failed";
export type ErrorCode =
  | "not_found"
  | "validation_error"
  | "unsupported_file_type"
  | "conflict"
  | "pipeline_failed"
  | "internal_error";

export type MatchType = "exact" | "shared" | "similar";
export type MatchLevel = "file" | "slide";
export type DuplicateType = "exact_file" | "shared_slide" | "similar_slide";
export type ScenarioKey = "today" | "replace_videos" | "remove_exact_duplicates" | "both";
export type Scope = "real_files" | "all_files";
export type OffboardingRecommendation = "eligible_after_approval" | "keep";
export type MediaType = "frame" | "slide" | "original";
export type SlideMatchType = "shared" | "similar";
export type HitType = "segment" | "slide" | "asset";
export type RemovalReason = "replaced_by_derived" | "exact_duplicate";
export type ChunkKind = "transcript_segment" | "slide_text";
export type WhisperModelName = "small" | "large-v3-turbo" | "large-v3";
export type WhisperDevice = "auto" | "cuda" | "cpu";

export interface Health {
  status: "ok";
  version: string;
}

export interface ApiErrorBody {
  code: ErrorCode;
  message: string;
  details: Record<string, unknown> | null;
}

export interface ErrorResponse {
  error: ApiErrorBody;
}

export interface AssetMetadata {
  title: string | null;
  author: string | null;
  doc_number: string | null;
  revision: string | null;
  date: string | null;
  language: string | null;
  duration_seconds: number | null;
}

export interface Segment {
  id: string;
  start: number;
  end: number;
  text: string;
  frame_id: string | null;
  speaker?: string | null;
}

export interface UniqueSlidesInfo {
  method: string;
  applied_as: string;
  applied_at: string | null;
  source_frame_count: number;
  unique_slide_count: number;
  run_count: number;
  source_frame_bytes: number;
  unique_slide_bytes: number;
  overlay_mask: Record<string, unknown> | null;
  params: Record<string, unknown>;
}

export interface PipelineInfo {
  version: string;
  model: string | null;
  frame_threshold: number | null;
  seconds: number;
  warnings?: string[] | null;
  unique_slides?: UniqueSlidesInfo | null;
}

export interface Asset {
  id: string;
  filename: string;
  kind: AssetKind;
  bytes: number;
  sha256: string;
  source_system: SourceSystem;
  source_simulated: boolean;
  owner: string;
  status: AssetStatus;
  created_at: string;
  derived_bytes: number;
  original_url: string;
  test_data: boolean;
}

export interface AssetList {
  assets: Asset[];
}

export interface DerivedSummary {
  derived_bytes: number;
  manifest_bytes: number;
  file_count: number;
  segment_count: number;
  frame_count: number;
  slide_count: number;
  bytes_by_kind: Record<string, number>;
  unique_slide_count: number | null;
  source_frame_count: number | null;
}

export interface Job {
  id: string;
  asset_id: string;
  status: JobStatus;
  progress: number;
  stage: string | null;
  stage_progress: number | null;
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
  elapsed_s: number | null;
  eta_s: number | null;
}

export interface AssetDetail {
  asset: Asset;
  metadata: AssetMetadata | null;
  derived: DerivedSummary | null;
  pipeline: PipelineInfo | null;
  latest_job: Job | null;
}

export interface FrameView {
  id: string;
  t_start: number;
  t_end: number;
  image_url: string;
  bytes: number;
  phash: string;
  matched_slide: string | null;
  slide: number | null;
}

export interface Timeline {
  asset_id: string;
  language: string | null;
  duration_seconds: number | null;
  original_url: string;
  segments: Segment[];
  frames: FrameView[];
}

export interface HashRecord {
  file_sha256: string;
  text_sha256: string;
  phash: string;
}

export interface SlideMatch {
  type: SlideMatchType;
  other_asset_id: string;
  other_slide_id: string;
  other_filename: string;
  other_page: number;
  other_source_system: SourceSystem;
  score: number;
  method: string;
}

export interface SlideView {
  id: string;
  page: number;
  text: string;
  hashes: HashRecord;
  image_url: string;
  bytes: number;
  matches: SlideMatch[];
}

export interface SlideList {
  asset_id: string;
  metadata: AssetMetadata | null;
  slides: SlideView[];
}

export interface MediaRef {
  type: MediaType;
  asset_id: string;
  item_id: string | null;
  url: string;
  bytes: number | null;
  t_start: number | null;
  t_end: number | null;
  page: number | null;
}

export interface SearchHit {
  hit_type: HitType;
  asset_id: string;
  filename: string;
  kind: AssetKind;
  source_system: SourceSystem;
  owner: string;
  text: string;
  snippet: string;
  start: number | null;
  end: number | null;
  page: number | null;
  item_id: string;
  frame_id: string | null;
  media: MediaRef | null;
  score: number;
}

export interface SearchResponse {
  query: string;
  total: number;
  hits: SearchHit[];
}

export interface DuplicateEvidence {
  method: string;
  sha256: string | null;
  text_sha256: string | null;
  phash_distance: number | null;
  text_similarity: number | null;
}

export interface DuplicateMember {
  asset_id: string;
  filename: string;
  source_system: SourceSystem;
  owner: string;
  bytes: number;
  slide_id: string | null;
  page: number | null;
  image_url: string | null;
}

export interface DuplicateGroup {
  id: string;
  type: DuplicateType;
  needs_review: boolean;
  score: number;
  evidence: DuplicateEvidence;
  members: DuplicateMember[];
}

export interface DuplicateCounts {
  exact_file: number;
  shared_slide: number;
  similar_slide: number;
}

export interface DuplicateReport {
  groups: DuplicateGroup[];
  counts: DuplicateCounts;
}

export interface RemovedItem {
  asset_id: string;
  filename: string;
  bytes: number;
  reason: RemovalReason;
  kept_copy_asset_id: string | null;
}

export interface StorageTotals {
  asset_count: number;
  original_bytes: number;
  video_original_bytes: number;
  document_original_bytes: number;
  derived_bytes: number;
  index_bytes: number;
  extra_exact_copy_bytes: number;
}

export interface ExcludedTestData {
  asset_count: number;
  original_bytes: number;
  derived_bytes: number;
  asset_ids: string[];
}

export interface StorageScenario {
  id: number;
  key: ScenarioKey;
  label: string;
  description: string;
  hypothetical: boolean;
  formula: string;
  before_bytes: number;
  after_bytes: number;
  saved_bytes: number;
  savings_pct: number | null;
  kept_original_bytes: number;
  derived_bytes: number;
  index_bytes: number;
  removed: RemovedItem[];
}

export interface StorageReport {
  generated_at: string;
  formula: "Savings % = (O − A) / O × 100";
  totals: StorageTotals;
  scenarios: StorageScenario[];
  not_counted: string[];
  information_lost: string[];
  notes: string[];
  scope: Scope;
  excluded_test_data: ExcludedTestData;
}

export interface DuplicateLocation {
  asset_id: string;
  filename: string;
  source_system: SourceSystem;
  owner: string;
}

export interface OffboardingRow {
  asset_id: string;
  filename: string;
  kind: AssetKind;
  bytes: number;
  source_system: SourceSystem;
  recommendation: OffboardingRecommendation;
  reason: string;
  duplicates_elsewhere: DuplicateLocation[];
}

export interface OffboardingSummary {
  total: number;
  eligible: number;
  keep: number;
  eligible_bytes: number;
}

export interface OffboardingReview {
  owner: string;
  generated_at: string;
  deletes_performed: false;
  rows: OffboardingRow[];
  summary: OffboardingSummary;
}

export interface Provenance {
  asset_id: string;
  filename: string;
  sha256: string;
  source_system: SourceSystem;
  source_simulated: boolean;
  owner: string;
  original_url: string;
}

export interface ExportChunk {
  schema_version: "1.0";
  chunk_id: string;
  kind: ChunkKind;
  text: string;
  start: number | null;
  end: number | null;
  page: number | null;
  frame_id: string | null;
  slide_id: string | null;
  image_url: string | null;
  language: string | null;
  speaker?: string | null;
  metadata: AssetMetadata;
  source: Provenance;
}

export interface ExportMatch {
  level: MatchLevel;
  type: MatchType;
  a: string;
  b: string;
  score: number;
  method: string;
}

export interface ExportAsset {
  schema_version: "1.0";
  exported_at: string;
  source: Provenance;
  kind: AssetKind;
  metadata: AssetMetadata;
  pipeline: PipelineInfo | null;
  chunks: ExportChunk[];
  frames: FrameView[];
  slides: SlideView[];
  matches: ExportMatch[];
}

export interface WhisperModelInfo {
  name: WhisperModelName;
  label: string;
  installed: boolean;
}

export interface SettingsUpdate {
  whisper_model: WhisperModelName;
  whisper_device: WhisperDevice;
}

export interface Settings {
  whisper_model: WhisperModelName;
  whisper_device: WhisperDevice;
  effective_model: string;
  effective_device: string;
  env_overrides: string[];
  models: WhisperModelInfo[];
  gpu_available: boolean | null;
}
