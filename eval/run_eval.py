"""python -m eval.run_eval [--provider rules|anthropic|openai] [--model M] [--prompt v1|v2]"""
import argparse
import sys
import json
import time
from collections import Counter
from pathlib import Path

from app import config
from app.db import DB
from app.pipeline import Pipeline

HERE = Path(__file__).parent
LABELS = ["Hot", "Warm", "Cold"]
FIELDS = ["budget_inr", "timeline_days", "authority", "service_category"]


def field_ok(name, want, got):
    if name == "timeline_days" and None not in (want, got):
        bucket = lambda d: 0 if d <= 30 else 1 if d <= 90 else 2
        return bucket(want) == bucket(got)
    return want == got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default=None)
    ap.add_argument("--model", default=None)
    ap.add_argument("--prompt", default=None)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    config.load_env()
    provider = args.provider or config.get("LLM_PROVIDER", "rules")

    results = []
    for line in (HERE / "dataset.jsonl").read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        db = DB(":memory:")
        pipe = Pipeline(db, provider=provider, model=args.model, version=args.prompt)
        start, tokens, ids, outs = time.perf_counter(), [0, 0], [], []
        for step in case["steps"]:
            out = pipe.ingest(step["source"], step["payload"])
            if "error" in out:
                raise SystemExit(f"{case['id']}: pipeline error, see errors table")
            outs.append(out)
            ids.append(out["lead_id"])
            if not out.get("duplicate_event"):
                tokens = [a + b for a, b in zip(tokens, out["tokens"])]
        degraded = db.one("SELECT COUNT(*) n FROM errors WHERE stage='llm'")["n"]
        first, last, want = outs[0], outs[-1], case["expect"]
        # A follow-up message in the same thread keeps the route that was already taken.
        route = last["route"] if last["route"] != "noted_for_owner" else first["route"]
        sent = db.run("SELECT template, COUNT(*) n FROM outbox GROUP BY template").fetchall()
        dup_ok = None
        if len(case["steps"]) > 1:
            dup_ok = len(set(ids)) == 1 and all(r["n"] == 1 for r in sent)
        results.append({
            "id": case["id"], "category": case["category"], "expected": want,
            "text": case["steps"][0]["payload"].get("text") or case["steps"][0]["payload"].get("message"),
            "score": last["score"], "route": route, "confidence": last["confidence"],
            "reason": last["reason"],
            "fields": {f: last["fields"].get(f) for f in FIELDS},
            "duplicate_ok": dup_ok, "degraded": degraded,
            "latency_ms": (time.perf_counter() - start) * 1000, "tokens": tokens})

    if provider != "rules" and all(r["degraded"] for r in results if r["expected"]["score"]):
        raise SystemExit("Every model call failed (check key/model). No report written: "
                         "these would be rules-baseline numbers.")

    scored = [r for r in results if r["expected"]["score"]]
    matrix = {a: Counter(r["score"] for r in scored if r["expected"]["score"] == a) for a in LABELS}
    per_class = {}
    for label in LABELS:
        tp = matrix[label][label]
        actual, predicted = sum(matrix[label].values()), sum(matrix[a][label] for a in LABELS)
        per_class[label] = {"precision": tp / predicted if predicted else 0, "recall": tp / actual if actual else 0}
    fielded = [r for r in scored]
    field_acc = {f: sum(field_ok(f, r["expected"][f], r["fields"][f]) for r in fielded) / len(fielded) for f in FIELDS}
    dups = [r for r in results if r["duplicate_ok"] is not None]
    lat = sorted(r["latency_ms"] for r in results)
    price_in, price_out = float(config.get("PRICE_IN_PER_MTOK", "0")), float(config.get("PRICE_OUT_PER_MTOK", "0"))
    total_in, total_out = sum(r["tokens"][0] for r in results), sum(r["tokens"][1] for r in results)
    cost = (total_in * price_in + total_out * price_out) / 1e6 / len(results)
    model = "rules-baseline" if provider == "rules" else args.model or config.get("LLM_MODEL", "claude-haiku-5-5")
    prompt = "n/a" if provider == "rules" else args.prompt or config.get("PROMPT_VERSION", "v2")
    summary = {
        "provider": provider, "model": model, "prompt": prompt, "cases": len(results),
        "score_accuracy": sum(r["score"] == r["expected"]["score"] for r in scored) / len(scored),
        "hot_recall": per_class["Hot"]["recall"],
        "hot_handled": sum(r["route"] in ("book_meeting", "human_review") for r in scored if r["expected"]["score"] == "Hot")
                       / sum(r["expected"]["score"] == "Hot" for r in scored),
        "routing_accuracy": sum(r["route"] == r["expected"]["route"] for r in results) / len(results),
        "field_accuracy": field_acc, "duplicate_correct": f"{sum(r['duplicate_ok'] for r in dups)}/{len(dups)}",
        "median_latency_ms": lat[len(lat) // 2], "p95_latency_ms": lat[int(len(lat) * 0.95)],
        "tokens_in": total_in, "tokens_out": total_out,
        "cost_per_lead_usd": cost if provider == "rules" or price_in or price_out else None,
        "degraded_cases": sum(bool(r["degraded"]) for r in results), "per_class": per_class,
        "confusion": {a: {p: matrix[a][p] for p in LABELS} for a in LABELS}}

    pct = lambda v: f"{v:.1%}"
    md = [f"# Evaluation: {model} / prompt {prompt}", "",
          f"Cases: {len(results)} ({len(scored)} with a score label)", "", "| Metric | Value |", "|---|---|",
          f"| Score accuracy | {pct(summary['score_accuracy'])} |",
          f"| Hot recall | {pct(summary['hot_recall'])} |",
          f"| Hot leads booked or sent to a human | {pct(summary['hot_handled'])} |",
          f"| Routing accuracy | {pct(summary['routing_accuracy'])} |",
          f"| Duplicate handling | {summary['duplicate_correct']} |",
          f"| Median / p95 latency (ms) | {summary['median_latency_ms']:.0f} / {summary['p95_latency_ms']:.0f} |",
          f"| Cost per lead (USD) | {'set PRICE_* in .env' if summary['cost_per_lead_usd'] is None else format(summary['cost_per_lead_usd'], '.6f')} |",
          f"| Cases that fell back to rules | {summary['degraded_cases']} |",
          "", "## Confusion matrix (rows = actual)", "", "| | Hot | Warm | Cold |", "|---|---|---|---|"]
    md += [f"| {a} | " + " | ".join(str(matrix[a][p]) for p in LABELS) + " |" for a in LABELS]
    md += ["", "| Class | Precision | Recall |", "|---|---|---|"]
    md += [f"| {k} | {pct(v['precision'])} | {pct(v['recall'])} |" for k, v in per_class.items()]
    md += ["", "| Field | Accuracy |", "|---|---|"] + [f"| {f} | {pct(v)} |" for f, v in field_acc.items()]
    md += ["", "## Misses", "", "| Case | Message | Expected | Got | Reason |", "|---|---|---|---|---|"]
    for r in results:
        e = r["expected"]
        if (e["score"] and r["score"] != e["score"]) or r["route"] != e["route"]:
            clean = r["text"][:70].replace("|", "/")
            md.append(f"| {r['id']} | {clean} | {e['score']} / {e['route']} | {r['score']} / {r['route']} | {r['reason']} |")

    name = f"{model}_{prompt}".replace("/", "-")
    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"{name}.json").write_text(json.dumps({"summary": summary, "cases": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / f"{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    table = ["| Model | Prompt | Accuracy | Hot recall | Routing | p95 ms | Cost/lead |", "|---|---|---|---|---|---|---|"]
    for f in sorted(out_dir.glob("*.json")):
        s = json.loads(f.read_text(encoding="utf-8"))["summary"]
        c = "not priced" if s["cost_per_lead_usd"] is None else f"${s['cost_per_lead_usd']:.6f}"
        table.append(f"| {s['model']} | {s['prompt']} | {pct(s['score_accuracy'])} | {pct(s['hot_recall'])} | "
                     f"{pct(s['routing_accuracy'])} | {s['p95_latency_ms']:.0f} | {c} |")
    (out_dir / "comparison.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
