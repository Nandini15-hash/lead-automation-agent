"""Replays samples/demo.jsonl so you can record the video. Usage: python demo.py [hot|warm|cold|adversarial|dedup]"""
import json
import sys
import sys

from app import config
from app.db import DB
from app.pipeline import Pipeline

sys.stdout.reconfigure(encoding="utf-8")
config.load_env()


def deliver(to, body):
    print(f"   >> SIMULATED SEND: {body}")


pipeline = Pipeline(DB(":memory:"), deliver=deliver)
wanted = sys.argv[1] if len(sys.argv) > 1 else None
for line in (config.ROOT / "samples" / "demo.jsonl").read_text(encoding="utf-8").splitlines():
    step = json.loads(line)
    if wanted and step["scenario"] != wanted:
        continue
    text = step["payload"].get("text") or step["payload"].get("message")
    print(f"\n=== {step['scenario'].upper()} [{step['source']}] {text}")
    r = pipeline.ingest(step["source"], step["payload"])
    print("   " + " | ".join(f"{k}={r.get(k)}" for k in
          ("score", "confidence", "route", "status", "owner", "duplicate_event") if r.get(k) is not None))
    print(f"   reason: {r.get('reason')}")
    print(f"   lead_id={r['lead_id']}")
