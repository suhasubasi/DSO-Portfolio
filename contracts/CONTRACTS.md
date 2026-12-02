# Shared Contracts

`contracts/` is the single source of truth shared by `backend/`, `pipeline/`, and `frontend/`.
The three components never import one another's internal modules; they communicate strictly via
these typed models and one atomic `manifest.json` per processed asset.

## 1. Files

| File | Purpose |
|---|---|
| `schema.sql` | SQLite relational schema + FTS5 `search_fts` virtual table |
| `thresholds.json` | Tunable pHash, key-frame, unique-slide, Whisper, and duplicate thresholds |
| `python/dso_contracts/models.py` | Hand-written Pydantic v2 contract models (backend + pipeline) |
| `python/dso_contracts/utils.py` | Shared text normalisation, pHash Hamming distance, safe path checks, atomic JSON writer |
| `ts/dso-contracts.ts` | TypeScript API interfaces consumed by the React frontend |

## 2. Manifest Hand-off

1. Backend stores uploaded `.mp4`, `.pdf`, or `.pptx` originals once under `data/originals/<asset_id>/<filename>` with read-only permissions and computes SHA-256.
2. Backend runs the offline pipeline in a subprocess:
   `python -m dso_pipeline process --asset-id <id> --kind video|document --input <original> --out <staging_dir>`
3. Pipeline writes derived artifacts (`transcript.json`, WebP `frames/` or `pages/`) and writes `manifest.json` **last** via atomic rename.
4. Backend validates `manifest.json` with `dso_contracts.models.Manifest`, publishes derived files atomically, ingests rows + FTS5 index into SQLite, and recomputes duplicate matches.

## 3. Duplicate Rules (`thresholds.json`)

- **Exact file (`exact_file`)**: identical file SHA-256 (`level='file'`).
- **Shared slide (`shared_slide`)**: identical normalised-text SHA-256 (`>= min_normalised_text_chars_for_text_match`) AND `pHash distance <= shared_slide_max_phash_distance`.
- **Similar slide (`similar_slide`)**: `SequenceMatcher` text ratio `>= similar_slide_min_text_ratio` OR close pHash distance (`<= similar_slide_max_phash_distance` on short-text slides), flagged `needs_review: true`.
- **Video-to-document slide matching**: each unique video key frame compares pHash (plus token Jaccard tie-breaker) against document slides to populate `matched_slide_id`.

## 4. Honest Storage Savings Formula

Processing alone adds derived data (`D`) and index bytes (`I`). Real storage is only reclaimed if a human approves removing originals after review:

```text
Savings % = (O - A) / O * 100      (null if O = 0)
O = measured original bytes in scope
D = measured derived_files + manifest.json bytes
I = measured SQLite + WAL index size
A = kept_original_bytes + D + I
```

- **Scenario 0 (`today`)**: `A = O + D + I` (negative savings — honest overhead)
- **Scenario 1 (`replace_videos`)**: removes ready video originals
- **Scenario 2 (`remove_exact_duplicates`)**: removes extra exact SHA-256 copies (keeps earliest upload)
- **Scenario 3 (`both`)**: union of Scenarios 1 and 2 without double counting

## 5. Non-Destructive Governance

- There is **no DELETE endpoint** for originals.
- `GET /api/offboarding?owner=<name>` only recommends `eligible_after_approval` when an exact SHA-256 copy exists owned by someone else, and always returns `deletes_performed: false`.
