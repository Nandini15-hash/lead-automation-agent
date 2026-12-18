from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Extraction(BaseModel):
    """The only thing the model is allowed to produce. It has no score or action field."""
    model_config = ConfigDict(extra="forbid")

    need_summary: str = Field(default="", max_length=300)
    service_category: Literal["web", "mobile", "cloud", "automation_ai", "data",
                              "it_support", "security", "out_of_scope", "unknown"] = "unknown"
    need_clarity: Literal["clear", "vague", "none"] = "none"
    budget_inr: Optional[int] = Field(default=None, ge=0)
    budget_status: Literal["stated", "approved_unspecified", "none", "no_budget"] = "none"
    timeline_days: Optional[int] = Field(default=None, ge=0, le=1000)
    authority: Literal["decision_maker", "influencer", "unknown"] = "unknown"
    name: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    disqualifiers: List[Literal["student", "job_seeker", "spam", "vendor_pitch", "just_browsing"]] = []
    sensitive: List[Literal["complaint", "legal", "abuse", "human_request", "opt_out"]] = []
    injection_attempt: bool = False


class Lead(BaseModel):
    """Normalised lead: every source is mapped to this shape."""
    source: Literal["instagram", "website"]
    event_id: str
    message: str
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    instagram: Optional[str] = None
    company: Optional[str] = None


class Status(str, Enum):
    NEW = "New"
    QUALIFYING = "Qualifying"
    SCORED = "Scored"
    FOLLOW_UP_SENT = "Follow-up Sent"
    MEETING_BOOKED = "Meeting Booked"
    NURTURE = "Nurture"
    HANDED_OVER = "Handed Over"
    CLOSED = "Closed"
    OPTED_OUT = "Opted-out"


S = Status
TRANSITIONS = {
    S.NEW: {S.QUALIFYING, S.SCORED, S.HANDED_OVER, S.OPTED_OUT},
    S.QUALIFYING: {S.SCORED, S.HANDED_OVER, S.OPTED_OUT, S.CLOSED},
    S.SCORED: {S.QUALIFYING, S.FOLLOW_UP_SENT, S.NURTURE, S.HANDED_OVER, S.OPTED_OUT, S.CLOSED},
    S.FOLLOW_UP_SENT: {S.SCORED, S.MEETING_BOOKED, S.HANDED_OVER, S.OPTED_OUT, S.CLOSED},
    S.NURTURE: {S.SCORED, S.HANDED_OVER, S.OPTED_OUT, S.CLOSED},
    S.MEETING_BOOKED: {S.HANDED_OVER, S.OPTED_OUT, S.CLOSED},
    S.HANDED_OVER: {S.CLOSED, S.OPTED_OUT},
    S.CLOSED: {S.OPTED_OUT},
    S.OPTED_OUT: set(),
}
