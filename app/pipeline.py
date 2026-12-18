"""Capture -> Qualify -> Store -> Score -> Act."""
import json
import re
import threading
import time

from . import actions, config, guardrails, llm
from .normalize import mask, normalize
from .schemas import Extraction, Status

S = Status


def merge(old: Extraction, new: Extraction) -> Extraction:
    """A later message fills gaps; a newer stated value replaces an older one."""
    data = old.model_dump()
    for key, value in new.model_dump().items():
        if value in (None, "unknown", "none", [], False, ""):
            continue
        if key == "need_clarity" and data[key] == "clear":
            continue
        data[key] = value
    return Extraction(**data)


class Pipeline:
    def __init__(self, db, provider=None, model=None, version=None,
                 transport=llm.call_model, deliver=actions.simulated_delivery, sleep=time.sleep):
        self.db, self.deliver, self.sleep = db, deliver, sleep
        self.llm = dict(provider=provider, model=model, version=version, transport=transport, sleep=sleep)
        self.lock = threading.Lock()  # one writer: assumes a single server process

    def send(self, lead_id, template, key, **extra):
        return actions.queue(self.db, lead_id, template, key, **extra)

    def _dispatch(self, result):
        """Runs after commit, so a rollback can never cause a second send."""
        lead_id = result["lead_id"]
        if not actions.dispatch(self.db, lead_id, self.deliver, self.sleep):
            if Status(self.db.lead(lead_id)["status"]) not in (S.HANDED_OVER, S.CLOSED, S.OPTED_OUT):
                self._handover(lead_id, "delivery failed", False)
                result.update(route="human_review")
        row = self.db.lead(lead_id)
        result.update(status=row["status"], owner=row["owner"])
        return result

    def ingest(self, source, payload):
        """Entry point for webhooks. Safe to call repeatedly with the same event."""
        with self.lock:
            lead = None
            try:
                lead = normalize(source, payload)
                seen = self.db.one("SELECT * FROM events WHERE event_id=? AND done=1", lead.event_id)
                if seen:
                    actions.dispatch(self.db, seen["lead_id"], self.deliver, self.sleep)  # crash recovery
                    return {**json.loads(seen["result"]), "duplicate_event": True}
                for attempt in range(1, 4):  # transient CRM write failures
                    try:
                        self.db.run("BEGIN")
                        result = self._process(lead)
                        self.db.run("INSERT OR REPLACE INTO events VALUES(?,?,1,?)",
                                    lead.event_id, result["lead_id"], json.dumps(result))
                        self.db.run("COMMIT")
                        break
                    except Exception:
                        if self.db.conn.in_transaction:
                            self.db.run("ROLLBACK")
                        if attempt == 3:
                            raise
                        self.sleep(attempt)
                return self._dispatch(result)
            except Exception as err:
                ref = lead.event_id if lead else source
                self.db.error("ingest", ref, f"{type(err).__name__}: {err}", mask(json.dumps(payload)))
                return {"error": "queued for retry", "event_id": ref}

    def _process(self, lead):
        db = self.db
        lead_id, is_new, conflict = db.resolve(lead)
        row = db.lead(lead_id)
        status = S(row["status"])
        sensitive, injection = guardrails.detect(lead.message)
        db.log(lead_id, "input", {"source": lead.source, "event": lead.event_id,
                                  "message": mask(lead.message)})

        if status == S.OPTED_OUT:
            return self._result(lead_id, "ignored_opted_out", is_new)
        if "opt_out" in sensitive:
            db.transition(lead_id, S.OPTED_OUT)
            return self._result(lead_id, "opted_out", is_new, sensitive=sensitive)

        # A reply choosing a slot: handled by code, no model needed.
        choice = re.fullmatch(r"\s*([1-9])[.)]?\s*", lead.message)
        offered = db.one("SELECT 1 x FROM outbox WHERE lead_id=? AND template='book' AND state='sent'", lead_id)
        if choice and offered and status == S.FOLLOW_UP_SENT and int(choice[1]) <= len(actions.slots()):
            url = config.get("MEETING_URL", "https://meet.google.com/your-room-code")
            self.send(lead_id, "confirm", "confirm", slot=actions.slots()[int(choice[1]) - 1], url=url)
            db.transition(lead_id, S.MEETING_BOOKED)
            db.update(lead_id, owner="sales")
            return self._result(lead_id, "meeting_requested", is_new)

        # Model sees masked text with instruction-like sentences removed.
        clean = mask(guardrails.strip_injection(lead.message))
        extracted, meta = llm.extract(clean, **self.llm)
        db.log(lead_id, "model_output", {**meta, "raw": mask(meta["raw"]), "parsed": extracted.model_dump()})
        if meta["degraded"]:
            db.error("llm", lead_id, "; ".join(meta["errors"]), clean)
        sensitive = sorted(set(sensitive) | set(extracted.sensitive))
        if "opt_out" in sensitive:
            db.transition(lead_id, S.OPTED_OUT)
            return self._result(lead_id, "opted_out", is_new, sensitive=sensitive, meta=meta)

        if row["fields"]:
            extracted = merge(Extraction(**json.loads(row["fields"])), extracted)
        if lead.company and not extracted.company:
            extracted.company = lead.company
        row = db.lead(lead_id)
        has_contact = bool(row["email"] or row["phone"])
        from .scoring import score
        s = score(extracted, has_contact, degraded=meta["degraded"])
        db.update(lead_id, fields=extracted.model_dump_json(), score=s["score"], reason=s["reason"],
                  confidence=s["confidence"], signals=json.dumps(s["signals"]),
                  messages=json.dumps(json.loads(row["messages"]) + [mask(lead.message)]))
        db.log(lead_id, "decision", s)

        route = self._route(lead_id, s, sensitive, injection or extracted.injection_attempt,
                            conflict, meta, extracted)
        db.log(lead_id, "action", {"route": route})
        return self._result(lead_id, route, is_new, sensitive=sensitive, meta=meta,
                            injection=injection or extracted.injection_attempt)

    def _handover(self, lead_id, why, acknowledge):
        if acknowledge:
            self.send(lead_id, "handover", "handover")
        self.db.transition(lead_id, S.HANDED_OVER)
        self.db.update(lead_id, owner="human")
        self.db.log(lead_id, "handover", {"why": why})

    def _route(self, lead_id, s, sensitive, injection, conflict, meta, x):
        db = self.db
        status = S(db.lead(lead_id)["status"])
        if status in (S.HANDED_OVER, S.MEETING_BOOKED, S.CLOSED):
            return "noted_for_owner"  # a human or meeting already owns this lead
        if sensitive:
            self._handover(lead_id, sensitive, acknowledge="abuse" not in sensitive)
            return "human_review"
        if conflict or meta["degraded"]:
            self._handover(lead_id, "identity conflict" if conflict else "model unavailable", False)
            return "human_review"
        rounds = db.lead(lead_id)["clarify_rounds"]
        missing = s["missing"]
        critical = "need" in missing or {"budget", "timeline"} <= set(missing)
        if s["score"] != "Hot" and not injection and status != S.FOLLOW_UP_SENT and status != S.NURTURE and critical and not x.disqualifiers \
                and x.service_category != "out_of_scope" and x.budget_status != "no_budget" \
                and rounds < config.MAX_CLARIFY_ROUNDS:
            questions = " ".join(actions.QUESTIONS[m] for m in missing[:2])
            if self.send(lead_id, "clarify", "clarify", questions=questions):
                db.update(lead_id, clarify_rounds=rounds + 1)
                db.transition(lead_id, S.QUALIFYING)
                return "clarify"
        # A short follow-up we asked for is scored with low confidence: let a person look.
        if s["confidence"] < config.MIN_CONFIDENCE or (injection and not x.disqualifiers):
            self._handover(lead_id, "injection attempt" if injection else "low confidence", False)
            return "human_review"
        db.transition(lead_id, S.SCORED)
        template, key, target, route = {
            "Hot": ("book", "book", S.FOLLOW_UP_SENT, "book_meeting"),
            "Warm": ("warm", "warm", S.FOLLOW_UP_SENT, "follow_up"),
            "Cold": ("nurture", "nurture", S.NURTURE, "nurture"),
        }[s["score"]]
        options = " ".join(f"{i}) {v}" for i, v in enumerate(actions.slots(), 1))
        queued = self.send(lead_id, template, key, slots=options)
        already = db.one("SELECT 1 x FROM outbox WHERE lead_id=? AND template=? AND state!='failed'", lead_id, template)
        if queued or already:
            db.transition(lead_id, target)
        elif s["score"] == "Hot":  # never lose a hot lead to a delivery problem
            self._handover(lead_id, "could not deliver booking message", False)
            return "human_review"
        elif target == S.NURTURE:
            db.transition(lead_id, S.NURTURE)
        return route

    def sweep(self, older_than_iso):
        """No reply to clarifying questions: finalise conservatively (never Hot)."""
        from .scoring import score
        done = []
        with self.lock:
            rows = self.db.run("SELECT * FROM leads WHERE status=? AND updated_at<=?",
                               S.QUALIFYING.value, older_than_iso).fetchall()
            for row in rows:
                x = Extraction(**json.loads(row["fields"]))
                s = score(x, bool(row["email"] or row["phone"]), unanswered=True)
                self.db.update(row["id"], score=s["score"], reason="No reply. " + s["reason"],
                               confidence=s["confidence"])
                self.db.transition(row["id"], S.SCORED)
                buying_signal = s["signals"]["budget"] or s["signals"]["timeline"]
                if s["score"] == "Cold" and not buying_signal:
                    self.db.transition(row["id"], S.NURTURE)
                else:
                    self._handover(row["id"], "no reply to clarifying question", False)
                done.append(row["id"])
        return done

    def _result(self, lead_id, route, is_new, sensitive=(), meta=None, injection=False):
        row = self.db.lead(lead_id)
        return {"lead_id": lead_id, "is_new": is_new, "route": route, "status": row["status"],
                "score": row["score"], "confidence": row["confidence"], "reason": row["reason"],
                "owner": row["owner"], "sensitive": list(sensitive), "injection": injection,
                "fields": json.loads(row["fields"] or "{}"),
                "tokens": [meta["input_tokens"], meta["output_tokens"]] if meta else [0, 0]}
