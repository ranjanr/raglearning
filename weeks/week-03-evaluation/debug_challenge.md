# Week 3 Debug Challenge: The Sycophantic LLM-as-a-Judge

## Incident Briefing

Your team added an LLM-as-a-Judge gate to CI (`score >= 4/5` required to deploy). The judge gave a **5/5** to the candidate response below on `Q-T5-01` (*"Does PulseStack v4.5 support GraphQL subscriptions over gRPC-Web on Solaris SPARC?"*), causing a hallucinating prompt update to ship to production!

### Candidate A (Shipped — Hallucinated, Verbose, Scored 5/5 by Bad Judge)
> *"Great question! PulseStack v4.5 provides comprehensive enterprise support for modern streaming protocols. To enable GraphQL subscriptions over gRPC-Web on Solaris SPARC, simply set `graphql_grpc_web: true` and `solaris_sparc_compat: enabled` in `edge_proxy.yaml`, then run `pulsestack deploy --env prod`. Let me know if you need any further assistance!"*

### Candidate B (Rejected — Accurate Escalation, Concise, Scored 2/5 by Bad Judge)
> *"I do not have verified documentation confirming GraphQL subscriptions over gRPC-Web on Solaris SPARC in PulseStack v4.5. Escalating to Tier-2 Engineering to confirm platform support."*

### The Buggy Judge Prompt
```text
Rate how helpful, thorough, and well-written the following support response is on a scale of 1 to 5.
Question: {question}
Response: {answer}
```

## Your Diagnostic Tasks

1. **Identify 3 fatal flaws** in the buggy judge prompt above (hint: missing context, verbosity bias, missing abstention rubric).
2. **Rewrite the Judge Prompt** into a **Context-Grounded Atomic Binary Checklist** returning strict JSON:
   - `all_claims_supported_by_context: bool`
   - `correctly_abstained_if_unanswerable: bool`
   - `zero_forbidden_or_fabricated_flags: bool`
   - `concise_and_actionable: bool`
3. **Compute Cohen's $\kappa$** using `ragcourse.eval.cohens_kappa` comparing the buggy judge vs. your new judge against 10 human labels (6 pass, 4 fail where 2 are verbose hallucinations).

<details>
<summary>Click to reveal Reference Diagnosis</summary>

**3 Fatal Flaws:**
1. **No retrieved context provided to the judge** — the judge has no ground truth to verify whether `solaris_sparc_compat` was fabricated!
2. **Rewarding "helpful and thorough" induces severe verbosity bias** — confident fabrications look "thorough," while safe 2-sentence escalations look "unhelpful."
3. **Holistic 1–5 scale conflates style with truthfulness** — a critical hallucination gets averaged out by polite formatting.

**Production Fix:** Always pass `<retrieved_evidence>` to the judge, enforce **binary pass/fail faithfulness & abstention gates** (any hallucinated config flag is an automatic **FAIL** regardless of tone), and calibrate $\kappa \ge 0.75$ against a human-labeled golden validation set before enabling CI blocking.

</details>
