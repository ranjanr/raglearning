# Week 8 Reading Digest: Production RAG Systems Design & Operations

---

### 1. What We Learned from a Year of Building with LLMs (Parts I–III)
- **Authors:** Eugene Yan, Bryan Bischof, Charles Frye, Hamel Husain, Jason Liu, Shreya Shankar (O'Reilly / Applied LLMs, 2024–2025)
- **Core Takeaway:** Field-tested tactical playbook emphasizing error analysis over blind complexity, golden datasets, prompt/retrieval separation, caching, and defensive engineering.

### 2. Your AI Product Needs Evals (Hamel Husain)
- **Core Takeaway:** Pragmatic blueprint for continuous eval flywheels: inspect real production traces weekly, convert every new customer failure into a permanent regression test in your golden set, and keep automated CI gates fast and calibrated.

### 3. Systematically Improving RAG Applications (Jason Liu)
- **Core Takeaway:** Treats RAG optimization as an iterative feedback flywheel: query segmentation (linear vs. non-linear clusters) → targeted retrieval upgrades → synthetic & real-ticket evaluation → latency/cost optimization.

### 4. Production Vector Search & Multi-Tenant Isolation Postmortems
- **Core Takeaway:** Real production failures rarely stem from cosine similarity formulas — they stem from **stale caches, un-tombstoned deletes, entity drift, runaway agent retries, and missing tenant keys in shared infrastructure**. Our Week 8 On-Call Gauntlet directly exercises all six!
