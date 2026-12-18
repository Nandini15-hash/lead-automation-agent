# Lead Automation Agent: Capture → Qualify → Store → Score → Act

Python 3.10+, SQLite, one dependency (pydantic). The LLM is pluggable (`rules` offline, `anthropic`, or any OpenAI-compatible endpoint). Follow-ups are simulated (logged), see Assumptions.

## Run it
```bash
pip install -r requirements.txt
cp .env.example .env                 # set LLM_PROVIDER, key, MEETING_URL
python -m unittest discover -s tests -t .   # 12 reliability/guardrail tests
python demo.py                       # hot, warm, cold, adversarial, dedup, replay
python -m app.server                 # webhooks on :8000
curl -X POST localhost:8000/webhook/website -d '{"submission_id":"1","email":"a@example.com","message":"I am the owner, need a website in 2 weeks, budget 2 lakh"}'
python eval/make_dataset.py && python -m eval.run_eval --provider anthropic --model claude-haiku-5-5 --prompt v2
```
With `LLM_PROVIDER=rules` everything runs offline with no key.

## Architecture
```mermaid
flowchart TD
  IG[Instagram payload] --> N[Normalise + mask PII]
  WEB[Website payload] --> N
  N --> E{Event seen?}
  E -- yes --> R[Return stored result: idempotent]
  E -- no --> D[Resolve identity: email / phone / handle]
  D --> G{Opt-out?}
  G -- yes --> OO[Opted-out: nothing more is sent]
  G -- no --> X[LLM extraction: schema, retry, repair]
  X -- fails 3x --> FB[Rules fallback + error queue + human]
  X --> SC[Code scores Hot/Warm/Cold + confidence]
  SC --> RT{Route}
  RT -- sensitive / injection / conflict / low confidence --> H[Human handover]
  RT -- critical info missing --> CQ[One clarifying message] --> NR{Reply in 24h?}
  NR -- yes --> X
  NR -- no --> SW[Sweep: never Hot; possible buyer to human]
  RT -- Hot --> B[Offer slots, then Meet link on reply]
  RT -- Warm --> WU[Templated follow-up]
  RT -- Cold --> NU[Nurture / park]
  B & WU & NU & CQ --> OB[(Outbox, committed first)] --> DL[Deliver after commit, 3 retries] -- fails --> H
  X & SC & RT --> AU[(Audit log, masked)]
```
**AI vs code.** The model only extracts facts. Its schema has no score or action field. Scoring, routing, status transitions, dedup, caps and opt-out are code. A prompt injection can therefore at most corrupt an extracted field, and instruction-like sentences are removed before the model sees the text.

| File | Role |
|---|---|
| `app/normalize.py` | Two source payloads → one `Lead`; phone/email/handle normalisation; masking |
| `app/guardrails.py` | Regex checks for opt-out, legal, complaint, abuse, human request, injection |
| `app/llm.py`, `app/rules.py` | Provider calls, retry/backoff, repair loop, offline baseline and fallback |
| `app/scoring.py` | Weighted rubric (`docs/scoring_rubric.md`) |
| `app/db.py`, `app/schemas.py` | SQLite model, identity table, transition table enforced in `DB.transition` |
| `app/actions.py` | Approved templates, transactional outbox, caps, delivery retries |
| `app/pipeline.py` | Orchestration, routing, sweep |
| `eval/` | 36-lead labelled set, harness, results; `prompts/` versioned prompts |

## Reliability
- **Idempotency:** each event id (or payload hash) is stored; replays return the stored result. Messages have a unique key per lead and purpose.
- **Transactional outbox:** messages are queued inside the DB transaction and delivered after commit, so a DB retry cannot cause a second send (`test_db_retry_does_not_send_twice`).
- **Failures:** model errors retry with backoff, then fall back to rules and go to a human. Malformed JSON is sent back to the model with the validation error. Failed CRM writes return HTTP 503 (so the sender retries) and are recorded in `errors` with masked payloads. Failed deliveries retry 3×, then the lead goes to a human.
- **Dedup:** email, phone or Instagram handle. If one message matches two existing leads, it goes to a human (no automatic merge).

## Assumptions (defend these in the walkthrough)
1. **Follow-ups are simulated** (logged, with a pluggable `deliver` function). Real Instagram needs Meta business approval, and sending real messages was out of scope for 48 hours.
2. **Hot "conversation"** = offer configured slots (`CONSULT_SLOTS`), then on a numeric reply send `MEETING_URL` (a real Meet/Teams room you create) and mark Meeting Booked. No calendar API is called, so availability is never invented.
3. Cap of **4 automated messages per lead**; **1 clarifying round** (≤2 questions); 24 h wait before the sweep.
4. Confidence below **0.6** → human. Budget floor ₹50,000. A bare 10-digit number is treated as Indian.
5. Hot requires score ≥ 70 **and** a clear in-scope need **and** a timeline ≤ 45 days. Warm ≥ 30. Disqualifiers force Cold.
6. A single process is assumed (a lock serialises ingestion). Production would use Postgres with row locks.
7. Disqualifiers persist across later messages. A student who becomes a buyer needs a human to reset.

## Evaluation
See `docs/evaluation_report.md`. Results are from the offline baseline and gpt-oss models via Groq's free tier. All model runs are single runs on 36 synthetic leads, and the report lists the contamination and rate-limit issues found. Chosen configuration: `LLM_MODEL=openai/gpt-oss-20b`, `PROMPT_VERSION=v3`.

## AI-assistance disclosure
I used Claude (Anthropic) as a coding assistant, which the brief allows. It drafted the first version of the code, the 36-lead dataset and labels, the rubric, prompts v1 and v2, and the documents. My own work:
- I set up and ran the project locally on Windows, which exposed a file-encoding bug (the ₹ symbol was misread), now fixed.
- I configured the Groq provider and debugged the wrong base URL, retired model names, and the daily and per-minute rate limits.
- I ran the evaluations on gpt-oss-120b and gpt-oss-20b, found that prompt v2's examples overlapped dataset cases, and ran a clean prompt v3.
- I discarded a run with 12 fallbacks to the rules baseline caused by the rate limit, and kept it as reliability evidence.
- I ran the 12 tests, ran the demo scenarios, edited prompt v3, and checked the staged files for secrets before pushing.

Limitations: I did not independently review the dataset labels, which were AI-drafted. The labels, rubric, prompts and code share one author. Each model run is a single run on 36 synthetic leads.
