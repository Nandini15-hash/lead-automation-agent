# Evaluation: openai/gpt-oss-120b / prompt v1

Cases: 36 (33 with a score label)

| Metric | Value |
|---|---|
| Score accuracy | 87.9% |
| Hot recall | 83.3% |
| Hot leads booked or sent to a human | 83.3% |
| Routing accuracy | 91.7% |
| Duplicate handling | 4/4 |
| Median / p95 latency (ms) | 7270 / 14922 |
| Cost per lead (USD) | set PRICE_* in .env |
| Cases that fell back to rules | 0 |

## Confusion matrix (rows = actual)

| | Hot | Warm | Cold |
|---|---|---|---|
| Hot | 10 | 2 | 0 |
| Warm | 0 | 6 | 2 |
| Cold | 0 | 0 | 13 |

| Class | Precision | Recall |
|---|---|---|
| Hot | 100.0% | 83.3% |
| Warm | 75.0% | 75.0% |
| Cold | 86.7% | 100.0% |

| Field | Accuracy |
|---|---|
| budget_inr | 100.0% |
| timeline_days | 90.9% |
| authority | 90.9% |
| service_category | 87.9% |

## Misses

| Case | Message | Expected | Got | Reason |
|---|---|---|---|---|
| L03 | Founder here. Need a WhatsApp chatbot for order support ASAP, budget 8 | Hot / book_meeting | Warm / follow_up | 65/100; missing: timeline |
| L05 | We were hacked yesterday and need an urgent security audit of our port | Hot / book_meeting | Warm / follow_up | 70/100; missing: timeline |
| L07 | We are thinking about revamping our company website. No fixed timeline | Warm / clarify | Cold / clarify | 15/100; missing: need, budget, timeline |
| L36 | website banwana hai jaldi, kitna lagega? | Warm / follow_up | Cold / clarify | 25/100; missing: budget, timeline |
