# video-intelligence

LLM-powered pipeline for extracting structured scientific and competitive intelligence
from conference video recordings. Built for AACR 2026 (272 sessions, 20.7M chars of
transcripts, 862 speaker records).

## Architecture

```
Stage 1: Crawl          Stage 2: Transcribe       Stage 3: Extract
─────────────────       ──────────────────────    ──────────────────────
Swapcard portal    →    Vimeo VTT captions    →   LLM dual-schema
(Playwright auth)       (signed URLs)              extraction
273 sessions            272 transcripts            862 + 926 records
```

See [`docs/architecture.md`](docs/architecture.md) for full technical details.

## Quick Start

```bash
pip install -r config/requirements.txt
playwright install chromium

# 1. Authenticate and crawl session list
python src/crawler/swapcard_session_crawler.py \
    --email your@email.com \
    --password yourpassword \
    --output sessions.csv

# 2. Download VTT transcripts
python src/crawler/vimeo_vtt_pipeline.py \
    --sessions sessions.csv \
    --auth auth.json \
    --output-dir transcripts/

# 3. Run dual-schema LLM extraction
cp config/.env.example config/.env
# edit config/.env with your OpenRouter keys
python src/extractor/extractor.py \
    --transcript-dir transcripts/ \
    --schema-a src/schemas/schema_a_scientific.json \
    --schema-b src/schemas/schema_b_competitive_intel.json \
    --output-a extractions/schema_a/ \
    --output-b extractions/schema_b/

# 4. Aggregate outputs
python src/extractor/aggregate.py \
    --schema-a-dir extractions/schema_a/ \
    --schema-b-dir extractions/schema_b/ \
    --output-dir outputs/
```

## Schemas

### Schema A: ScientificTalkExtraction_v2
Structured scientific extraction per speaker:
- Targets (gene/protein, alteration, pathway, modality, compound)
- Clinical data (metric, value, CI, n, population, comparator, maturity)
- Biomarkers, models, combination strategies, open questions
- `novelty_flag`: first_in_class | best_in_class | me_too | platform_technology | ...
- `clinical_stage`: preclinical → IND_enabling → phase_1 → ... → approved

### Schema B: CompetitiveIntelExtraction_v2
Competitive intelligence per speaker:
- `rhetorical_signals`: verbatim quotes only
- `cognitive_dissonance`: observation vs. contradictory conclusion
- `vulnerability_identified`: failing target, failure type, mechanistic blindspot
- `trial_dilution_risk`: flawed enrollment, missing biomarker, statistical concern
- `crispro_opportunity`: opportunity type, priority, transcript evidence

## Corpus Stats (AACR 2026)

| Metric | Value |
|--------|-------|
| Sessions | 272 with transcripts |
| Total text | 20,655,689 chars |
| Schema A records | 862 speakers |
| Schema B records | 926 speakers |
| Clinical data entries | 1,480 |
| Cognitive dissonance hits | 464 |
| CrisPRO opportunities | 1,763 |

## Key Technical Discoveries

1. **FullStory cookie bug**: `_fs_cd_cp_pRdRgnTnF68pCV2F` causes Swapcard GraphQL
   to return HTML instead of JSON — strip from all GraphQL requests.

2. **Apollo Persisted Queries**: AACR 2026 session list APQ hash:
   `24b2095fe6b1d0c26e88eb28b19cca633e423a77c135a3da52798bb6935c1340`

3. **Vimeo pipeline**: embed page → `player.vimeo.com/video/{id}/config?h={hash}`
   → signed VTT URL (expires ~24h).

4. **Rate limits**: OpenRouter free tier shares rate limit pool per account —
   rotating keys on the same account does not increase throughput.

5. **NCT hallucination**: LLM-extracted NCT numbers with round-number suffixes
   are likely fabricated. Verify against ClinicalTrials.gov before use.

## Model

Primary: `openai/gpt-oss-120b:free` via OpenRouter  
Fallback: `google/gemma-4-31b-it:free` via OpenRouter  
See [`docs/model_selection.md`](docs/model_selection.md) for full test matrix.

## Known Issues

- Schema B `talk_id` uses `::unknown::` instead of speaker last name — join key
  between Schema A and B is broken. Fix in next extractor version.
- VTT speech-to-text garbles drug names (e.g., "duraxon rasib" for RMC-6236).
  Clinical numbers are reliable; compound names need verification.
