"""The control plane: every request passes the same checks, in the same order."""
import hashlib
import hmac
from pathlib import Path

import yaml

from . import guardrails, providers
from .ledger import Ledger
from .retrieval import Retriever, coverage, load_chunks

ROOT = Path(__file__).resolve().parent.parent
REFUSAL = "I can't find that in the documents you have access to."


class Denied(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


class Gateway:
    def __init__(self, policy=None, ledger=None, provider_overrides=None):
        self.policy = policy or yaml.safe_load((ROOT / "config/policy.yaml").read_text())
        self.ledger = ledger or Ledger()
        self.retriever = Retriever(load_chunks(ROOT / "data/docs"))
        self.providers = dict(provider_overrides or {})

    def authenticate(self, key: str) -> str:
        digest = hashlib.sha256((key or "").encode()).hexdigest()
        for name, team in self.policy["teams"].items():
            if hmac.compare_digest(digest, team["key_sha256"]):
                return name
        raise Denied(401, "unknown API key")

    def ask(self, key: str, question: str, model: str = "local-extractive") -> dict:
        name = self.authenticate(key)
        team = self.policy["teams"][name]
        clean, pii = guardrails.redact(question)
        with self.ledger.lock:  # one request at a time, so limits cannot be passed by parallel calls
            def deny(status, reason):
                self.ledger.record(name, model, reason, clean)
                raise Denied(status, reason)

            if model not in team["models"]:
                deny(403, "model not allowed for this team")
            if self.ledger.calls_last_minute(name) >= team["requests_per_minute"]:
                deny(429, "rate limit reached")
            if self.ledger.spend_this_month(name) >= team["monthly_budget_usd"]:
                deny(402, "monthly budget used")
            if guardrails.looks_like_injection(clean):
                deny(400, "possible prompt injection")

            cfg = self.policy["retrieval"]
            hits = self.retriever.search(clean, set(team["roles"]), cfg["top_k"])
            hits = [c for c in hits if coverage(clean, c) >= cfg["min_coverage"]]
            if not hits:
                self.ledger.record(name, model, "refused", clean)
                return {"answer": REFUSAL, "sources": [], "redacted": pii, "cost_usd": 0.0}

            price = self.policy["models"][model]
            if model not in self.providers:
                self.providers[model] = providers.build(price)
            answer = self.providers[model].generate(clean, hits)
            # Estimate: about four characters per token.
            tokens_in = (len(clean) + sum(len(c.text) for c in hits)) / 4
            cost = round(tokens_in / 1000 * price["usd_per_1k_input"]
                         + len(answer) / 4000 * price["usd_per_1k_output"], 8)
            sources = [c.id for c in hits]
            self.ledger.record(name, model, "answered", clean, ",".join(sources), cost)
            return {"answer": answer, "sources": sources, "redacted": pii, "cost_usd": cost}

    def usage(self, key: str) -> dict:
        name = self.authenticate(key)
        return {"team": name, "spend_usd": self.ledger.spend_this_month(name),
                "budget_usd": self.policy["teams"][name]["monthly_budget_usd"],
                "outcomes": self.ledger.outcomes(name)}
