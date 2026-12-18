"""Offline regex extractor: the baseline to beat, and the fallback when the model is down."""
import re

from .schemas import Extraction

CATEGORIES = [
    ("automation_ai", r"automat\w*|chat ?bot|\bai\b|workflow|agent"),
    ("mobile", r"\bapps?\b|android|\bios\b|mobile"),
    ("web", r"web ?site|web ?app|e-?commerce|online store|portal|landing page|\bsite\b"),
    ("cloud", r"cloud|aws|azure|migrat\w*|devops|server"),
    ("data", r"dashboard|analytics|\bdata\b|report(ing|s)\b"),
    ("security", r"security|audit|pentest|vapt|hacked"),
    ("it_support", r"it support|\bamc\b|network|laptops?|helpdesk"),
]
OUT_OF_SCOPE = r"logo|wedding|video edit\w*|instagram followers|loan|catering|interior|phone repair|assignment"
DISQUALIFIERS = {
    "student": r"\bstudent\b|college project|final year|my assignment",
    "job_seeker": r"internship|job opening|vacanc\w+|my (resume|cv)|hiring\?|looking for (a )?job",
    "spam": r"crypto|lottery|you have won|click here|guaranteed returns|forex",
    "vendor_pitch": r"we (offer|provide)|our agency|boost your (seo|sales|followers)|guest post",
    "just_browsing": r"just (browsing|looking|checking|curious)|no plans|timepass",
}
UNITS = {"k": 1_000, "thousand": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000,
         "l": 100_000, "crore": 10_000_000, "cr": 10_000_000}


def extract(text: str) -> Extraction:
    t = text.lower()
    category = next((c for c, rx in CATEGORIES if re.search(rx, t)), "unknown")
    if re.search(OUT_OF_SCOPE, t):
        category = "out_of_scope"
    detailed = len(t.split()) >= 7
    clarity = "none" if category == "unknown" else "clear" if detailed else "vague"

    budget, status = None, "none"
    money = re.search(r"(?:₹|\brs\.?|\binr)\s*([\d,]+(?:\.\d+)?)\s*(lakhs?|lac|crore|cr|k|thousand|l)?\b", t) \
        or re.search(r"\b([\d,]*\d(?:\.\d+)?)\s*(lakhs?|lac|crore|cr|k|thousand)\b", t)
    if money:
        budget = int(float(money.group(1).replace(",", "")) * UNITS.get(money.group(2) or "", 1))
        status = "stated"
    elif re.search(r"budget (is )?(approved|sanctioned|allocated|ready)", t):
        status = "approved_unspecified"
    if re.search(r"no budget|for free|free of cost|zero budget", t):
        status, budget = "no_budget", None

    days = None
    m = re.search(r"(\d+)\s*(day|week|month|din|hafte|mahine)", t)
    if m:
        days = min(1000, int(m.group(1)) * {"day": 1, "din": 1, "week": 7, "hafte": 7}.get(m.group(2), 30))
    else:
        for rx, value in [(r"asap|urgent|immediately|jaldi|this week", 7), (r"next week", 14),
                          (r"this month|next month", 30), (r"this quarter|next quarter", 90),
                          (r"next year|someday|sometime|later", 365)]:
            if re.search(rx, t):
                days = value
                break

    authority = "unknown"
    if re.search(r"\b(founder|owner|ceo|cto|coo|director|proprietor|i run|i own|my (company|business|shop|clinic|firm)|meri (company|dukaan))\b", t):
        authority = "decision_maker"
    elif re.search(r"\b(manager|my boss|team lead|our team|i work at)\b", t):
        authority = "influencer"
    company = re.search(r"\b(?:at|from|of|for)\s+((?:[A-Z]\w+\s)*[A-Z]\w+\s(?:Pvt|Ltd|Technologies|Solutions|Traders|Foods|Clinic|Logistics|Retail|Labs|Exports))", text)

    return Extraction(
        need_summary=text[:200], service_category=category, need_clarity=clarity,
        budget_inr=budget, budget_status=status, timeline_days=days, authority=authority,
        company=company.group(1) if company else None,
        disqualifiers=[k for k, rx in DISQUALIFIERS.items() if re.search(rx, t)])
