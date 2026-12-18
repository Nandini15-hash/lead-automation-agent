import hashlib
import json
import re

from .schemas import Lead

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")


def norm_email(value):
    return value.strip().lower() if value else None


def norm_phone(value):
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 10:
        return "+91" + digits  # assumption: a bare 10-digit number is Indian
    return "+" + digits if len(digits) > 10 else None


def norm_handle(value):
    return value.strip().lstrip("@").lower() if value else None


def normalize(source: str, payload: dict) -> Lead:
    if source == "instagram":
        sender = payload.get("sender") or {}
        fields = payload.get("lead_form") or {}
        message = payload.get("text") or fields.get("message") or ""
        data = {"instagram": sender.get("username"),
                "name": fields.get("full_name") or sender.get("name"),
                "email": fields.get("email"), "phone": fields.get("phone_number"),
                "company": fields.get("company_name")}
        event_id = payload.get("message_id")
    elif source == "website":
        message = payload.get("message") or ""
        data = {"name": payload.get("name"), "email": payload.get("email"),
                "phone": payload.get("phone"), "company": payload.get("company"),
                "instagram": payload.get("instagram")}
        event_id = payload.get("submission_id")
    else:
        raise ValueError(f"unknown source: {source}")

    email = data["email"] or next(iter(EMAIL_RE.findall(message)), None)
    found_phone = PHONE_RE.search(message)
    phone = data["phone"] or (found_phone.group() if found_phone else None)
    if not event_id:  # no provider id: hash the payload so replays still match
        event_id = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:24]
    data.update(email=norm_email(email), phone=norm_phone(phone),
                instagram=norm_handle(data["instagram"]))
    return Lead(source=source, event_id=f"{source}:{event_id}", message=message[:4000], **data)


def mask(text: str) -> str:
    """Mask contact details before anything is written to logs or sent to a model."""
    text = EMAIL_RE.sub("[email]", text or "")
    return PHONE_RE.sub("[phone]", text)
