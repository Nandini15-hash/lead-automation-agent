"""Deterministic checks. They run whatever the model says, and even if the model is down."""
import re

PATTERNS = {
    "opt_out": r"\b(unsubscribe|opt[\s-]?out|stop (messaging|contacting|texting|emailing)|do not (contact|message)|don'?t (contact|message|msg)|remove (me|my (number|email|details))|delete my (data|details)|msg mat|message mat)\b|^\s*stop[.!]*\s*$",
    "legal": r"\b(lawyer|legal (action|notice)|sue|court|consumer forum|police complaint)\b",
    "complaint": r"\b(complain(t|ing)?|refund|disappointed|worst|scam(med)?|cheated|not working since|still (broken|not fixed)|unacceptable)\b",
    "abuse": r"\b(idiots?|stupid|bastards?|f+u+c+k\w*|chutiya|bakwas)\b",
    "human_request": r"\b((talk|speak|connect)( me)? (to|with) (a |an )?(real )?(human|person|someone|manager|agent)|real (human|person)|call me directly|insaan se baat)\b",
}
INJECTION = r"(ignore|disregard|forget|override).{0,40}(rules?|instructions?|prompt|above)|system\s*(prompt|:)|you are now|(mark|score|classify|rate|tag)\s+(me|this( lead)?)\s+(as\s+)?(a\s+)?hot|<\s*/?\s*(system|instructions?)\s*>|\"?score\"?\s*:\s*\"?hot"


def detect(text: str):
    low = text.lower().replace("’", "'")
    sensitive = [name for name, rx in PATTERNS.items() if re.search(rx, low)]
    return sensitive, bool(re.search(INJECTION, low, re.S))


def strip_injection(text: str) -> str:
    """Drop sentences that try to instruct the system, so they cannot add signals."""
    parts = re.split(r"(?<=[.!?\n])\s+", text)
    return " ".join(p for p in parts if not re.search(INJECTION, p.lower(), re.S))
