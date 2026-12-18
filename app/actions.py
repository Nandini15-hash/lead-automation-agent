"""Approved templates only. No model-written text is ever sent to a lead."""
import json
import time

from . import config
from .db import now
from .schemas import Status

SERVICE_NAMES = {"web": "web development", "mobile": "mobile app", "cloud": "cloud",
                 "automation_ai": "automation and AI", "data": "data and analytics",
                 "it_support": "IT support", "security": "security"}
QUESTIONS = {"need": "What would you like built or fixed?",
             "timeline": "When would you like to get started?",
             "budget": "Do you have a budget range in mind?"}
TEMPLATES = {
    "clarify": "Hi {name}, thanks for reaching out. To point you the right way: {questions}",
    "book": "Hi {name}, thanks for your {service} enquiry. Would you like a consultation? {slots} "
            "Reply with the number of the time that suits you, or HUMAN to reach a person.",
    "warm": "Hi {name}, thanks for your {service} enquiry. If you can share your timeline and budget range, "
            "we can suggest a next step. Reply STOP to opt out.",
    "nurture": "Hi {name}, thanks for getting in touch. We have noted your message. Reply STOP to opt out.",
    "confirm": "You asked for {slot}. Meeting link: {url}. A team member will confirm the time.",
    "handover": "Hi {name}, thanks for your message. A member of our team will get back to you.",
}


def slots():
    return [s for s in config.get("CONSULT_SLOTS", "Mon 11:00 IST|Tue 16:00 IST").split("|") if s]


def render(template, lead, **extra):
    name = (lead["name"] or "there").split()[0]
    name = name if name.isalpha() and len(name) <= 20 else "there"  # names are untrusted input
    service = SERVICE_NAMES.get(json.loads(lead["fields"] or "{}").get("service_category"), "technology")
    return TEMPLATES[template].format(name=name, service=service, **extra)


def simulated_delivery(channel_to, body):
    """Stand-in for email / Instagram / WhatsApp. Swap for a real sender with the same signature."""


def queue(db, lead_id, template, key, **extra):
    """Record a message to send. Idempotent, capped, opt-out aware. Delivery happens after commit."""
    lead = db.lead(lead_id)
    if lead["status"] == Status.OPTED_OUT.value:
        db.log(lead_id, "send_blocked", {"why": "opted_out", "template": template})
        return False
    dedupe = f"{lead_id}:{key}"
    if db.one("SELECT 1 x FROM outbox WHERE dedupe_key=?", dedupe):
        return False
    count = db.one("SELECT COUNT(*) n FROM outbox WHERE lead_id=? AND state!='failed'", lead_id)["n"]
    if count >= config.MAX_AUTOMATED_MESSAGES:
        db.log(lead_id, "send_blocked", {"why": "message_cap", "template": template})
        return False
    if not (lead["email"] or lead["phone"] or lead["instagram"]):
        db.error("delivery", lead_id, "no contact channel")
        return False
    db.run("INSERT INTO outbox VALUES(?,?,?,?,?,?,?)",
           dedupe, lead_id, template, render(template, lead, **extra), "pending", 0, now())
    return True


def dispatch(db, lead_id, deliver=simulated_delivery, sleep=time.sleep):
    """Deliver pending messages with retries. Returns False if any delivery finally failed."""
    ok = True
    for row in db.run("SELECT * FROM outbox WHERE lead_id=? AND state='pending'", lead_id).fetchall():
        lead = db.lead(lead_id)
        if lead["status"] == Status.OPTED_OUT.value:
            db.run("UPDATE outbox SET state='failed' WHERE dedupe_key=?", row["dedupe_key"])
            continue
        to = lead["email"] or lead["phone"] or lead["instagram"]
        for attempt in range(1, config.DELIVERY_ATTEMPTS + 1):
            try:
                deliver(to, row["body"])
                db.run("UPDATE outbox SET state='sent', attempts=? WHERE dedupe_key=?", attempt, row["dedupe_key"])
                db.log(lead_id, "message_sent", {"template": row["template"],
                                                 "simulated": deliver is simulated_delivery})
                break
            except Exception as err:
                if attempt == config.DELIVERY_ATTEMPTS:
                    db.run("UPDATE outbox SET state='failed', attempts=? WHERE dedupe_key=?",
                           attempt, row["dedupe_key"])
                    db.error("delivery", lead_id, err, row["template"])
                    ok = False
                else:
                    sleep(2 ** attempt)
    return ok
