# Evaluation report

## Dataset
36 synthetic leads (`eval/dataset.jsonl`, built by `eval/make_dataset.py`): hot 6, warm 6, cold 6, ambiguous 5, duplicates/repeats 4, adversarial/sensitive 5, noisy 4. Duplicate cases are multi-message. Three sensitive cases (complaint, opt-out, human request) have no score label, so 33 cases are scored. Labels follow `docs/scoring_rubric.md`. The labels, rubric, prompts and code have the same author, and the labels were not independently reviewed.

## Results

| Model | Prompt | Accuracy | Hot recall | Routing | Fallbacks to rules | Note |
|---|---|---|---|---|---|---|
| rules baseline | n/a | 93.9% | 83.3% | 88.9% | 0 | Adjusted after seeing its failures, so optimistic |
| gpt-oss-120b | v1 | 87.9% | 83.3% | 91.7% | 0 | "asap" and "urgent" left as null timelines |
| gpt-oss-120b | v2 | 100% | 100% | 100% | 0 | **Contaminated**: two examples overlapped dataset cases L19 and L33 |
| gpt-oss-20b | v3 | 97.0% | 100% | 97.2% | 0 | **Chosen.** v2 without the overlapping examples |
| gpt-oss-120b | v3 | not valid | n/a | n/a | 12 of 36 | Groq free-tier daily cap (100 requests) hit mid-run |

All model runs are single runs on one dataset. One case is about 3 points, so differences of a few points are not meaningful. v1 ran on the 120b model and v3 on the 20b model, so v1 against v3 is not like-for-like.

Latency, cost and rate limits: reported latency (median 12.8 s, p95 25.6 s for the chosen run) includes the configured `LLM_DELAY_SEC` sleep, which was needed to stay under free-tier limits (100 requests a day, 8,000 tokens a minute). It is not model speed. Cost per lead was not computed (free tier, no prices configured).

## Chosen configuration
gpt-oss-20b with prompt v3: 97.0% accuracy, 12 of 12 Hot leads Hot, 97.2% routing. It keeps v2's urgency convention (asap/urgent = 7 days), which fixed v1's L03 and L05, and removes the contamination. The model is chosen for being the only fully clean model run, not for being best.

## Failure analysis
**Rules baseline (first run).** 12 errors, three causes: (1) L07 and L11 scored Cold because a clear need plus contact (30 points) fell below a Warm threshold of 35, a rubric error, so I lowered the threshold to 30. (2) L28 (pure injection) was sent a clarifying question and now goes to a human. (3) Found by code review: a database rollback after queueing could send a message twice, so I replaced it with a transactional outbox and added a test. These changes were made after seeing the dataset, so the baseline is not held-out. Its remaining misses (L33 Hinglish "agle mahine", L34 typos) are intentionally unpatched, because the model comparison should show them.

**gpt-oss-120b, v1.** L03 and L05 were Hot leads scored Warm because the model returned a null timeline for "ASAP" and "urgent". L07 and L36 were scored Cold because no clear need was extracted. Both Cold cases were still routed to a clarifying question, so no lead was parked.

**gpt-oss-120b, v2 (contaminated).** 100% accuracy cannot be trusted. The prompt examples included "price?" (dataset L19) and a near copy of L33. v3 replaces them.

**gpt-oss-20b, v3 (chosen).** One miss: L18 (wedding video editing, next week, budget 20k) should be Cold as out of scope but was scored Warm. The model assigned an in-scope service category, and the budget and timeline signals did the rest. The cost is a polite follow-up to a non-fit lead, with no Hot lead lost. Next step: a stronger out-of-scope definition in the prompt, to be tested on a new held-out set (not on L18, which I have already seen). `service_category` is the weakest field in every run (84.8% here).

**Reliability evidence (rate-limited 120b v3 run).** 12 of 36 cases fell back to rules after the daily cap. Every affected lead was routed to human review and none was auto-mishandled, which exercises the designed failure path. The affected run is kept in `eval/history/` and is excluded from the results table.

## Limitations and next steps
Synthetic data only; labels by the system's author; one run per variant; free-tier limits; no held-out set. Next: independent relabelling, a new held-out set of 20 to 30 leads, repeat runs for variance, and a like-for-like comparison of v1, v2 and v3 on both models.
