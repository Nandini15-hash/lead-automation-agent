"""LLM extraction with schema validation, retry, repair and fallback."""
import json
import random
import re
import time
import urllib.request

from . import config, rules
from .schemas import Extraction


class ModelError(Exception):
    pass


def _post(url, headers, body):
    req = urllib.request.Request(url, json.dumps(body).encode(),
                        {"content-type": "application/json", "user-agent": "lead-automation/1.0", **headers})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def call_model(provider, model, system, messages):
    """Return (text, input_tokens, output_tokens)."""
    if provider == "anthropic":
        out = _post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": config.get("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 1500, "system": system, "messages": messages})
        text = "".join(b.get("text", "") for b in out["content"] if b["type"] == "text")
        return text, out["usage"]["input_tokens"], out["usage"]["output_tokens"]
    if provider == "openai":
        out = _post(config.get("OPENAI_BASE_URL", "https://api.openai.com/v1") + "/chat/completions",
                    {"authorization": "Bearer " + config.get("OPENAI_API_KEY")},
                    {"model": model, "messages": [{"role": "system", "content": system}, *messages]})
        usage = out.get("usage", {})
        return (out["choices"][0]["message"]["content"],
                usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
    raise ModelError(f"unknown provider {provider}")


def load_prompt(version):
    template = (config.ROOT / "prompts" / f"extract_{version}.md").read_text(encoding="utf-8")
    return template.replace("{schema}", json.dumps(Extraction.model_json_schema()))


def extract(text, provider=None, model=None, version=None, transport=call_model, sleep=time.sleep):
    """Return (Extraction, meta). Never raises: falls back to rules and flags it."""
    provider = provider or config.get("LLM_PROVIDER", "rules")
    model = model or config.get("LLM_MODEL", "claude-haiku-5-5")
    version = version or config.get("PROMPT_VERSION", "v3")
    meta = {"provider": provider, "model": "rules-baseline" if provider == "rules" else model,
            "prompt_version": "n/a" if provider == "rules" else version, "attempts": 0,
            "degraded": False, "input_tokens": 0, "output_tokens": 0, "raw": "", "errors": []}
    if provider == "rules":
        return rules.extract(text), meta

    system = load_prompt(version)
    base = [{"role": "user", "content": "<lead_message>\n" +
             text.replace("<", "&lt;") + "\n</lead_message>"}]
    messages = base
    for attempt in range(1, config.LLM_ATTEMPTS + 1):
        meta["attempts"] = attempt
        sleep(float(config.get("LLM_DELAY_SEC") or 0))
        try:
            raw, tin, tout = transport(provider, model, system, messages)
            meta["input_tokens"] += tin
            meta["output_tokens"] += tout
            meta["raw"] = raw
            match = re.search(r"\{.*\}", raw, re.S)
            if not match:
                raise ValueError("no JSON object in reply")
            return Extraction.model_validate_json(match.group()), meta
        except ValueError as err:  # includes pydantic errors: ask the model to repair
            meta["errors"].append(f"invalid output: {str(err)[:200]}")
            messages = base + [{"role": "assistant", "content": meta["raw"] or "(empty)"},
                               {"role": "user", "content": f"That did not validate: {str(err)[:500]}. "
                                "Reply with the corrected JSON object only."}]
        except Exception as err:  # timeouts, 429, 5xx: back off and retry
            meta["errors"].append(f"call failed: {type(err).__name__}")
            if attempt < config.LLM_ATTEMPTS:
                sleep(2 ** attempt + random.random())
    meta["degraded"] = True
    return rules.extract(text), meta
