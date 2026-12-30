"""Ask a model one question. Model names: `ollama/NAME`, `claude-...`, or `NAME@BASE_URL` for any OpenAI-style API."""
import hashlib
import json
import os
import threading
import urllib.request
from pathlib import Path


def _post(url, body, key=None):
    head = {"Content-Type": "application/json"}
    if key:
        head["Authorization"] = f"Bearer {key}"
    with urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), head), timeout=300) as r:
        return json.load(r)


def ask_ollama(name, prompt, limit):
    r = _post(os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/chat", dict(
        model=name, stream=False, think=False, keep_alive="10m", messages=[dict(role="user", content=prompt)],
        options=dict(temperature=0, seed=1, num_predict=limit, num_ctx=4096)))
    return r["message"]["content"], r.get("prompt_eval_count", 0), r.get("eval_count", 0)


def ask_openai_style(name, base, prompt, limit):
    r = _post(base.rstrip("/") + "/chat/completions", dict(
        model=name, max_tokens=limit, messages=[dict(role="user", content=prompt)]), os.environ.get("MODEL_API_KEY"))
    use = r.get("usage", {})
    return r["choices"][0]["message"]["content"] or "", use.get("prompt_tokens", 0), use.get("completion_tokens", 0)


_client = None


def ask_claude(name, prompt, limit):
    """Refusals count as wrong answers. No fallback model is set on purpose: its answers would be
    counted as if they came from the model under test."""
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()
    # these models think before they answer, so they need room beyond the answer itself
    r = _client.messages.create(model=name, max_tokens=limit + 4000, messages=[dict(role="user", content=prompt)])
    text = "" if r.stop_reason == "refusal" else "".join(b.text for b in r.content if b.type == "text")
    return text, r.usage.input_tokens, r.usage.output_tokens


def ask(model, prompt, limit=400):
    if model.startswith("ollama/"):
        return ask_ollama(model[7:], prompt, limit)
    if model.startswith("claude-"):
        return ask_claude(model, prompt, limit)
    if "@" in model:
        name, base = model.split("@", 1)
        return ask_openai_style(name, base, prompt, limit)
    raise ValueError(f"unknown model {model!r}: use ollama/NAME, claude-..., or NAME@https://host/v1")


class Saved:
    """Keeps every answer on disk, so a stopped run goes on without paying twice."""

    def __init__(self, path, ask=ask):
        self.path, self.ask, self.lock = Path(path), ask, threading.Lock()
        self.have = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf8").splitlines():
                row = json.loads(line)
                self.have[row["key"]] = row

    def __call__(self, model, prompt, limit):
        key = hashlib.sha256(json.dumps([model, prompt, limit]).encode()).hexdigest()[:24]
        if key not in self.have:
            text, tin, tout = self.ask(model, prompt, limit)
            row = dict(key=key, model=model, text=text, tokens_in=tin, tokens_out=tout)
            with self.lock:
                self.have[key] = row
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path, "a", encoding="utf8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return self.have[key]
