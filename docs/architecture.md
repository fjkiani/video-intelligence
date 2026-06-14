# Architecture: AACR 2026 Video Intelligence Pipeline

## Overview

Three-stage pipeline that transforms a Swapcard-hosted conference portal into a
structured intelligence corpus:

```
Stage 1: Crawl          Stage 2: Transcribe       Stage 3: Extract
─────────────────       ──────────────────────    ──────────────────────
Swapcard portal    →    Vimeo VTT captions    →   LLM dual-schema
(Playwright auth)       (signed URLs, ~24h)        extraction (GPT-OSS 120B)
GraphQL APQ             272 sessions               862 Schema A records
273 sessions            20.7M chars total          926 Schema B records
```

## Stage 1: Swapcard Session Crawler

**File**: `src/crawler/swapcard_session_crawler.py`

### Authentication Flow
1. Launch Playwright (Chromium, headless=False for JS hydration)
2. Navigate to `https://connect.aacr26.org`
3. Dismiss cookie banner: `[data-hook="cookie-banner-accept-all-button"]`
4. Click login: `button[data-hook="login-top"]`
5. Wait 2s for React portal hydration
6. Fill email/password, submit
7. Export cookies to `auth.json`

### Session Enumeration
- GraphQL endpoint: `https://connect.aacr26.org/api/graphql`
- Uses Apollo Persisted Queries (APQ) — no query body needed, only hash
- APQ hash: `24b2095fe6b1d0c26e88eb28b19cca633e423a77c135a3da52798bb6935c1340`
- Event ID (base64): `RXZlbnRfNDMzMDk2Nw==` → `Event_4330967`
- Paginate 50 sessions/page until empty response

### Critical Bug: FullStory Cookie
The cookie `_fs_cd_cp_pRdRgnTnF68pCV2F` (injected by FullStory analytics) causes
the GraphQL endpoint to return HTML instead of JSON. **Strip this cookie from all
GraphQL requests.**

## Stage 2: Vimeo VTT Pipeline

**File**: `src/crawler/vimeo_vtt_pipeline.py`

### Pipeline
1. Fetch Swapcard session page HTML
2. Extract Vimeo embed: `player.vimeo.com/video/{video_id}?h={h_hash}`
3. Hit player config: `https://player.vimeo.com/video/{video_id}/config?h={h_hash}`
4. Extract signed VTT URL from `request.text_tracks[].url`
5. Download VTT from `https://captions.vimeo.com/captions/{id}.vtt?expires=...&sig=...`
6. Parse: strip timestamps, deduplicate consecutive lines, normalize whitespace
7. Save as plain text to `transcripts/{slug}.txt`

### Key Facts
- VTT URLs expire ~24h after generation — regenerate if stale
- 272/273 sessions had captions (1 failure: AI-Based Tissue Biomarkers)
- Total corpus: 20,655,689 chars | Avg: 75,940 | Min: 27,949 | Max: 114,275
- Sessions >90K chars: 45 | Sessions >100K chars: 10

## Stage 3: LLM Dual-Schema Extraction

**File**: `src/extractor/extractor.py`

### Model Configuration
| Parameter | Value |
|-----------|-------|
| Primary model | `openai/gpt-oss-120b:free` (OpenRouter) |
| Fallback model | `google/gemma-4-31b-it:free` (OpenRouter) |
| max_tokens | 8,000 |
| temperature | 0.1 |
| CALL_SLEEP | 10s between calls |
| MAX_RETRIES | 6 |

### Key Rate Limit Discovery
Both OpenRouter keys share the same rate limit pool when they belong to the same
`creator_user_id`. Rotating keys does NOT double throughput — it only provides
failover. The 434-second retry-after on 429 errors is per-account, not per-key.

### Auto-Chunking
Sessions >85,000 chars AND <3 speakers extracted are automatically split into
overlapping chunks and re-extracted. Threshold chosen empirically — sessions
above this length frequently hit the 8K token output limit mid-JSON.

### Anti-Reap Heartbeat
A daemon thread writes a timestamp to `heartbeat.txt` every 300 seconds to
prevent platform inactivity termination during long extraction runs.

### JSON Extraction (Robust)
The extractor uses a multi-pass JSON repair strategy:
1. Strip `<think>...</think>` blocks (reasoning model artifacts)
2. Strip markdown code fences
3. Find outermost `[...]` array
4. Try `json.loads()` directly
5. On failure: strip trailing commas, retry
6. On failure: extract complete `{...}` objects one by one

### Schema A: ScientificTalkExtraction_v2
19 fields per speaker record. Key fields:
- `talk_id`: `{session_slug}::{speaker_last_name}::{index}`
- `clinical_stage`: enum (preclinical | IND_enabling | phase_1 | ... | approved)
- `novelty_flag`: enum (first_in_class | best_in_class | me_too | ...)
- `targets[]`: gene/protein, alteration, pathway, modality, compound_name
- `clinical_data[]`: metric, value, CI, n, population, comparator, maturity
- `combination_strategies[]`: with_agent, rationale, phenotype, stage

### Schema B: CompetitiveIntelExtraction_v2
11 fields per speaker record. Key fields:
- `rhetorical_signals[]`: **direct quotes only**, never paraphrased
- `cognitive_dissonance[]`: must cite both observation AND contradictory conclusion
- `vulnerability_identified[]`: failing target, failure type, mechanistic blindspot
- `trial_dilution_risk[]`: flawed enrollment, missing biomarker, statistical concern
- `crispro_opportunity[]`: opportunity type, priority, transcript evidence, CrisPRO angle

## Corpus Statistics (Final)

| Metric | Value |
|--------|-------|
| Sessions crawled | 273 |
| Sessions with transcripts | 272 |
| Schema A files | 264 |
| Schema B files | 266 |
| Total speakers (A) | 862 |
| Total speakers (B) | 926 |
| Clinical data entries | 1,480 |
| Cognitive dissonance hits | 464 |
| CrisPRO opportunities | 1,763 |

## Known Issues

1. **Schema B `talk_id` mismatch**: Schema B records use `::unknown::` instead of
   the speaker last name used in Schema A. The join key between schemas is broken
   for sessions where the extractor didn't propagate the speaker slug. Fix: pass
   speaker name explicitly in the Schema B prompt.

2. **NCT number hallucination**: LLM-extracted NCT numbers with round-number
   suffixes (e.g., NCT04512345) are likely fabricated. Verify all NCTs against
   ClinicalTrials.gov before use.

3. **VTT compound name garbling**: Speech-to-text introduces phonetic errors in
   drug names (e.g., "duraxon rasib" for RMC-6236, "deraxone rasip" for the same
   compound). Clinical numbers are reliable; compound names need verification.
