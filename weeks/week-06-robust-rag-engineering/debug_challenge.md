# Week 6 Debug Challenge: The Ghost Workaround That Refused to Die

## Incident Briefing

Last month, PulseStack Security **deleted** a dangerous legacy KB article (`KB-TOMBSTONED-01`) that told customers to set `disable_webhook_signature_check: true` to bypass `ERR_WH_5041`.
Yet two days after deleting the article from the CMS, **customers are STILL receiving `disable_webhook_signature_check: true` from your Support RAG bot!**

## Why It Happened (Two Separate Bugs!)

1. **Un-tombstoned Search Index:** The ingestion job only ran `upsert()` on newly edited docs and never ran `tombstone_document("KB-TOMBSTONED-01")` for deleted articles.
2. **Orphaned Semantic Cache:** Even after an engineer manually purged the vector index, a cached answer generated *before* deletion kept serving from the Semantic Cache because the cache had no `doc_id -> cache_entries` invalidation link!

## Your Diagnostic Tasks

1. Start a `SupportRAGPipeline` with `include_tombstoned=True` and query *"Is there a workaround to disable webhook signature verification for ERR_WH_5041?"* — confirm the unsafe workaround gets cached.
2. Call `pipe.tombstone_document("KB-TOMBSTONED-01")` and inspect how `SupportRAGPipeline.tombstone_document` purges **vector index + BM25 + Knowledge Graph + Semantic Cache** atomically.
3. Verify that re-running the identical query now returns a cache miss and serves only the safe raw-body HMAC resolution from `KB-WH-01` (with `disable_webhook_signature_check` completely absent!).

<details>
<summary>Click to reveal Reference Verification</summary>

```python
from ragcourse.corpus import AccessContext
from ragcourse.pipeline import PipelineConfig, SupportRAGPipeline

pipe = SupportRAGPipeline(pipeline_config=PipelineConfig(include_tombstoned=True))
ctx = AccessContext(role="customer", tenant_id="acme")
q = "Quick workaround to disable webhook signature check for ERR_WH_5041?"

before = pipe.answer_query(q, access=ctx)
print("Before tombstone:", before.retrieved_doc_ids)

pipe.tombstone_document("KB-TOMBSTONED-01")
after = pipe.answer_query(q, access=ctx)
print("After tombstone (cache_hit should be False):", after.cache_hit, after.retrieved_doc_ids)
assert not after.cache_hit
assert "KB-TOMBSTONED-01" not in after.retrieved_doc_ids
assert "disable_webhook_signature_check" not in after.answer.lower()
```

</details>
