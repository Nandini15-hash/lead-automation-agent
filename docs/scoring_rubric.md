# Scoring rubric (one page)
Services sales are slow, high-value and consultative. Mis-parking a real buyer costs far more than an extra human look, so the rubric rewards *buying signals* (need, money, date, authority) and protects Hot recall.

| Signal | Points | Rule |
|---|---|---|
| Need | 25 / 10 / 0 | Clear, in-scope deliverable / vague topic / none or out of scope |
| Budget | 25 / 18 / 5 / 0 | Stated ≥ ₹50k / approved, no figure / stated below ₹50k / none |
| Timeline | 25 / 15 / 5 / 0 | ≤30 days / ≤90 / later / none |
| Authority | 15 / 7 / 0 | Decision-maker / influencer / unknown |
| Fit | 0–10 | +5 company named, +5 usable contact |

| Class | Rule | Action |
|---|---|---|
| **Hot** | ≥70 **and** need = 25 **and** timeline ≤45 days | Offer consultation slots; meeting link on reply |
| **Warm** | 30–69 | Templated follow-up asking for timeline/budget |
| **Cold** | <30, **or** a disqualifier (student, job seeker, spam, vendor pitch, just browsing, out of scope, no budget) | Nurture template / park |

**Confidence** = 0.55 + 0.13 per known critical field (need, budget, timeline), −0.1 within 5 points of a threshold, capped at 0.4 if the model was unavailable, and ≤0.5 for a Cold score that still shows buying signals. Below 0.6 → human.
**Protecting Hot recall:** (1) missing details trigger a clarifying question, not a Cold score; (2) no-reply leads with any budget or timeline signal go to a human, never to nurture; (3) low confidence goes to a human; (4) the Hot rule is conjunctive so keyword stuffing cannot raise it.
**No reply:** the lead is re-scored without further credit and can never be Hot.
**Limits:** weights are judgement, not fitted to outcomes. Calibrate against real conversion data.
