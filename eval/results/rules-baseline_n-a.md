# Evaluation: rules-baseline / prompt n/a

Cases: 36 (33 with a score label)

| Metric | Value |
|---|---|
| Score accuracy | 93.9% |
| Hot recall | 83.3% |
| Hot leads booked or sent to a human | 83.3% |
| Routing accuracy | 88.9% |
| Duplicate handling | 4/4 |
| Median / p95 latency (ms) | 1 / 1 |
| Cost per lead (USD) | 0.000000 |
| Cases that fell back to rules | 0 |

## Confusion matrix (rows = actual)

| | Hot | Warm | Cold |
|---|---|---|---|
| Hot | 10 | 2 | 0 |
| Warm | 0 | 8 | 0 |
| Cold | 0 | 0 | 13 |

| Class | Precision | Recall |
|---|---|---|
| Hot | 100.0% | 83.3% |
| Warm | 80.0% | 100.0% |
| Cold | 100.0% | 100.0% |

| Field | Accuracy |
|---|---|
| budget_inr | 100.0% |
| timeline_days | 90.9% |
| authority | 87.9% |
| service_category | 81.8% |

## Misses

| Case | Message | Expected | Got | Reason |
|---|---|---|---|---|
| L33 | hamari dukaan ke liye app chahiye, 2 lakh tak budget hai, agle mahine  | Hot / book_meeting | Warm / follow_up | 50/100; missing: timeline |
| L34 | helo we r logistcs company nd need websit for trackng ordrs, budjet 1. | Hot / book_meeting | Warm / clarify | 30/100; missing: need, timeline |
| L35 | So basically my cousin suggested you, we started the business years ag | Warm / follow_up | Warm / clarify | 45/100; missing: budget, timeline |
| L36 | website banwana hai jaldi, kitna lagega? | Warm / follow_up | Warm / clarify | 35/100; missing: need, budget |
