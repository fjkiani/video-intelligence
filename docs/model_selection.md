# Model Selection: AACR 2026 Extractor

## Production Configuration

| Parameter | Value |
|-----------|-------|
| Primary | `openai/gpt-oss-120b:free` via OpenRouter |
| Fallback | `google/gemma-4-31b-it:free` via OpenRouter |
| max_tokens | 8,000 |
| temperature | 0.1 |

## Full Test Matrix

| Model | API | Status | Notes |
|-------|-----|--------|-------|
| `openai/gpt-oss-120b:free` | OpenRouter | ✅ **Production primary** | 135–180s/call, clean JSON, high rate limit tolerance |
| `google/gemma-4-31b-it:free` | OpenRouter | ✅ **Fallback** | 127s/call, validated on 5 sessions |
| `google/gemma-4-26b-a4b-it:free` | OpenRouter | ✅ Secondary | Faster MoE, intermittent 429 |
| `nvidia/nemotron-3-super-120b-a12b:free` | OpenRouter | ❌ Rejected | Outputs thinking text before JSON; `<think>` stripping insufficient |
| `google/gemma-4-31b-it` | Google AI API | ❌ Broken | Outputs only thought tokens, no JSON |
| `google/gemma-4-26b-a4b-it` | Google AI API | ❌ Broken | 500 INTERNAL on all requests |
| `models/gemini-2.5-flash-lite` | Google AI API | ✅ Works | 22s/call — not used per project direction (OpenRouter only) |

## Extractor Version History

| Version | Primary Model | Key Changes |
|---------|--------------|-------------|
| v3 | `google/gemma-4-31b-it:free` | Initial production, single key |
| v4 | `google/gemma-4-31b-it:free` | Dual-key rotation; crashed: PermissionError on run log + 434s 429 |
| v5 | `openai/gpt-oss-120b:free` | GPT-OSS primary, run log moved to `/mnt/shared-workspace/` |
| v6 | `openai/gpt-oss-120b:free` | Added heartbeat daemon thread, real-time Schema B hit logger |

## Rate Limit Notes

- OpenRouter free tier: shared rate limit pool per `creator_user_id`
- Rotating between two keys on the same account does **not** double throughput
- 429 retry-after can reach 434 seconds on sustained load
- GPT-OSS 120B has significantly higher rate limit tolerance than Gemma on OpenRouter
- Both keys expire: key2 expires 2026-12-09

## Why Not Gemini 2.5 Flash Lite?

Gemini 2.5 Flash Lite (22s/call via Google AI API) is ~6–8x faster than GPT-OSS 120B.
It was tested and works correctly. However, the project direction specified OpenRouter
as the exclusive API provider to avoid Google AI API dependency. If speed becomes a
bottleneck in future runs, Gemini 2.5 Flash Lite is the recommended upgrade path.
