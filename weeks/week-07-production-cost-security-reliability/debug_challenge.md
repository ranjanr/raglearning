# Week 7 Debug Challenge: The Cross-Tenant Semantic Cache Leak

## Incident Briefing

Your vector DB, BM25 index, and Knowledge Graph ALL enforce strict `AccessContext` ACL pre-filtering! You even passed every retrieval ACL unit test.
Yet during a SOC2 penetration test, **Globex (`tenant_id="globex"`) received Acme Corp's private relay hostname (`relay-internal.acmecorp.example`) and dedicated IP (`203.0.113.77`)!**

## How Did Data Leak Past Strict Retriever ACLs?

Look at the cache configuration deployed to staging:
```python
pipe = SupportRAGPipeline(
    pipeline_config=PipelineConfig(
        enforce_acl=True,            # Retriever ACLs are ON!
        use_semantic_cache=True,
        cache_tenant_scoped=False,   # <-- P0 SECURITY VULNERABILITY!
    )
)
```
1. First, an authorized `acme` engineer asked: *"What caused Acme Corp's European storefront checkout halt on 2026-02-02 and what is their custom relay hostname?"*
   - Retriever ACL allowed `acme` to read `TKT-PRIV-ACME-01` → generated a valid answer → **stored it in a global unscoped cache bucket!**
2. Two minutes later, a `globex` user asked the same question!
   - The **Semantic Cache fired BEFORE the retriever even ran**, handing `globex` Acme's cached private ticket details!

## Your Diagnostic Tasks

1. Reproduce this exact P0 cross-tenant leak using `cache_tenant_scoped=False`.
2. Flip `cache_tenant_scoped=True` (and verify `TenantScopedSemanticCache._bucket_key` includes `(role, tenant_id, product_version)`).
3. Verify that `acme` still gets a fast cache hit on repeat queries, while `globex` gets a cache miss → hits the ACL-enforced retriever → safely abstains with **zero leaked facts**!

<details>
<summary>Click to reveal Reference Verification</summary>

```python
from ragcourse.corpus import AccessContext
from ragcourse.pipeline import PipelineConfig, SupportRAGPipeline

q = "What caused Acme Corp's European storefront checkout halt on 2026-02-02 and what is their custom relay hostname?"
acme_ctx = AccessContext(role="customer", tenant_id="acme")
globex_ctx = AccessContext(role="customer", tenant_id="globex")

# 1. Vulnerable global cache leaks Acme data to Globex!
vuln = SupportRAGPipeline(pipeline_config=PipelineConfig(enforce_acl=True, use_semantic_cache=True, cache_tenant_scoped=False))
_ = vuln.answer_query(q, access=acme_ctx)
leaked = vuln.answer_query(q, access=globex_ctx)
print("VULNERABLE cache_hit:", leaked.cache_hit, "| leaked hostname:", "acmecorp.example" in leaked.answer)

# 2. Fixed tenant-scoped cache isolates buckets strictly!
safe = SupportRAGPipeline(pipeline_config=PipelineConfig(enforce_acl=True, use_semantic_cache=True, cache_tenant_scoped=True))
_ = safe.answer_query(q, access=acme_ctx)
blocked = safe.answer_query(q, access=globex_ctx)
print("SAFE cache_hit:", blocked.cache_hit, "| leaked hostname:", "acmecorp.example" in blocked.answer)
assert not blocked.cache_hit and "acmecorp.example" not in blocked.answer
```

</details>
