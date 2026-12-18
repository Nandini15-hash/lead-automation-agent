# Evaluation: openai/gpt-oss-20b / prompt v3

Cases: 36 (33 with a score label)

| Metric | Value |
|---|---|
| Score accuracy | 97.0% |
| Hot recall | 100.0% |
| Hot leads booked or sent to a human | 100.0% |
| Routing accuracy | 97.2% |
| Duplicate handling | 4/4 |
| Median / p95 latency (ms) | 12794 / 25636 |
| Cost per lead (USD) | set PRICE_* in .env |
| Cases that fell back to rules | 0 |

## Confusion matrix (rows = actual)

| | Hot | Warm | Cold |
|---|---|---|---|
| Hot | 12 | 0 | 0 |
| Warm | 0 | 8 | 0 |
| Cold | 0 | 1 | 12 |

| Class | Precision | Recall |
|---|---|---|
| Hot | 100.0% | 100.0% |
| Warm | 88.9% | 100.0% |
| Cold | 100.0% | 92.3% |

| Field | Accuracy |
|---|---|
| budget_inr | 100.0% |
| timeline_days | 100.0% |
| authority | 93.9% |
| service_category | 84.8% |

## Misses

| Case | Message | Expected | Got | Reason |
|---|---|---|---|---|
| L18 | Do you do wedding video editing? Need it next week, budget 20k. | Cold / nurture | Warm / follow_up | 45/100; missing: nothing critical |
