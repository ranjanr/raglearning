# Week 8 Debug Challenge: Surviving the 6-Incident On-Call Gauntlet

## Mission Briefing

It's Friday at 4:30 PM and your newly launched **PulseStack Support Intelligence** service is firing **6 simultaneous P0/P1 alerts**.

Run the broken gauntlet to inspect every live failure:
```bash
python weeks/week-08-capstone-production-diagnosis/incident_gauntlet.py --mode broken
```

## Your On-Call Checklist

For each of the 6 incidents (`INC-1` through `INC-6`):
1. Read the failing gate output and identify **which pipeline layer failed** (Chunking, Reranker, Knowledge Graph, Semantic Cache, ACL Partitioning, or Sanitizer).
2. Explain **why** a naive unit test missed it (e.g., `INC-5` passed every *retriever* ACL test because the leak lived inside the *cache*!).
3. Verify your root-cause diagnosis by inspecting the `fixed=True` branch in [incident_gauntlet.py](incident_gauntlet.py) and running:
```bash
python weeks/week-08-capstone-production-diagnosis/incident_gauntlet.py --mode fixed
```
4. Ensure all **6/6 gates PASS** and add a regression check in `tests/test_ragcourse.py` so none of these 6 incidents can ever regress in CI!
