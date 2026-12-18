"""Score is computed by code from extracted signals. The model never chooses it."""
from .schemas import Extraction

BUDGET_FLOOR_INR = 50_000


def score(x: Extraction, has_contact: bool, degraded: bool = False, unanswered: bool = False):
    signals = {}
    in_scope = x.service_category not in ("out_of_scope", "unknown")
    signals["need"] = (25 if x.need_clarity == "clear" and in_scope else
                       10 if x.need_clarity != "none" and x.service_category != "out_of_scope" else 0)
    if x.budget_status == "stated" and x.budget_inr is not None:
        signals["budget"] = 25 if x.budget_inr >= BUDGET_FLOOR_INR else 5
    else:
        signals["budget"] = 18 if x.budget_status == "approved_unspecified" else 0
    days = x.timeline_days
    signals["timeline"] = 0 if days is None else 25 if days <= 30 else 15 if days <= 90 else 5
    signals["authority"] = {"decision_maker": 15, "influencer": 7, "unknown": 0}[x.authority]
    signals["fit"] = (5 if x.company else 0) + (5 if has_contact else 0)
    total = sum(signals.values())

    missing = []
    if x.need_clarity != "clear":
        missing.append("need")
    if x.budget_status == "none":
        missing.append("budget")
    if x.timeline_days is None:
        missing.append("timeline")

    disqualified = bool(x.disqualifiers) or x.service_category == "out_of_scope" \
        or x.budget_status == "no_budget"
    if disqualified:
        label, confidence = "Cold", 0.9
        reason = "Disqualifier: " + (", ".join(x.disqualifiers) or
                                     ("no budget" if x.budget_status == "no_budget" else "out of scope"))
    else:
        # Hot needs the total AND a clear need AND a near-term date: protects against keyword stuffing.
        hot = total >= 70 and signals["need"] == 25 and days is not None and days <= 45
        label = "Hot" if hot else "Warm" if total >= 30 else "Cold"
        known = 3 - len(missing)
        confidence = 0.55 + 0.13 * known
        edge = min(abs(total - 30), abs(total - 70))
        if edge < 5:
            confidence -= 0.1
        if label == "Cold" and signals["need"] > 0 and signals["timeline"] + signals["budget"] >= 15:
            confidence = min(confidence, 0.5)  # possible buyer about to be parked
        reason = f"{total}/100; missing: {', '.join(missing) or 'nothing critical'}"
    if unanswered and label == "Hot":
        label = "Warm"
    if degraded:
        confidence = min(confidence, 0.4)
    return {"score": label, "points": total, "confidence": round(min(confidence, 0.95), 2),
            "reason": reason, "signals": signals, "missing": missing}
