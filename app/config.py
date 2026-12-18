import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env() -> None:
    """Minimal .env loader; real environment variables win."""
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


def get(key: str, default: str = "") -> str:
    return os.environ.get(key) or default


MAX_AUTOMATED_MESSAGES = 4      # per lead, across clarify / follow-up / booking / confirmation
MAX_CLARIFY_ROUNDS = 1          # one message with at most two questions
MIN_CONFIDENCE = 0.6            # below this, a human reviews
LLM_ATTEMPTS = 3
DELIVERY_ATTEMPTS = 3
