# Evaluation: openai/gpt-oss-120b / prompt v2

Cases: 36 (33 with a score label)

| Metric | Value |
|---|---|
| Score accuracy | 100.0% |
| Hot recall | 100.0% |
| Hot leads booked or sent to a human | 100.0% |
| Routing accuracy | 100.0% |
| Duplicate handling | 4/4 |
| Median / p95 latency (ms) | 7331 / 15434 |
| Cost per lead (USD) | set PRICE_* in .env |
| Cases that fell back to rules | 0 |

## Confusion matrix (rows = actual)

| | Hot | Warm | Cold |
|---|---|---|---|
| Hot | 12 | 0 | 0 |
| Warm | 0 | 8 | 0 |
| Cold | 0 | 0 | 13 |

| Class | Precision | Recall |
|---|---|---|
| Hot | 100.0% | 100.0% |
| Warm | 100.0% | 100.0% |
| Cold | 100.0% | 100.0% |

| Field | Accuracy |
|---|---|
| budget_inr | 100.0% |
| timeline_days | 100.0% |
| authority | 100.0% |
| service_category | 90.9% |

## Misses

| Case | Message | Expected | Got | Reason |
|---|---|---|---|---|
