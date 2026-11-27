import json
import re
from dataclasses import dataclass
import httpx
from .config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL
from .schemas import NormalizedLead

@dataclass(frozen=True)
class Qualification:
    score: int
    classification: str
    reason: str
    mode: str
    def as_dict(self) -> dict[str, object]:
        return {"score": self.score, "classification": self.classification, "reason": self.reason, "mode": self.mode}


def classification_for(score: int) -> str:
    return "hot" if score >= 70 else "warm" if score >= 40 else "cold"


def mock_score(lead: NormalizedLead) -> Qualification:
    text = f"{lead.message} {lead.source}".lower()
    score, signals = 25, []
    groups = (
        (("pricing", "price", "quote", "budget", "cost"), 18, "mentions pricing or budget"),
        (("book", "meeting", "demo", "call", "schedule"), 20, "asks to arrange a conversation"),
        (("asap", "urgent", "this week", "today", "immediately"), 18, "signals near-term timing"),
        (("automation", "workflow", "integrate", "integration", "crm", "ai"), 12, "describes a relevant automation need"),
    )
    for terms, points, reason in groups:
        if any(term in text for term in terms):
            score += points
            signals.append(reason)
    if lead.email and lead.phone:
        score += 7
        signals.append("provided both email and phone")
    score = min(score, 100)
    reason = "; ".join(signals[:2]) if signals else "limited buying intent in the message"
    return Qualification(score, classification_for(score), reason, "mock")


def llm_score(lead: NormalizedLead) -> Qualification:
    if not OPENAI_API_KEY:
        return mock_score(lead)
    response = httpx.post(
        f"{OPENAI_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
        json={
            "model": OPENAI_MODEL, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "Score this inbound business lead from 0 to 100 using only the submitted message and contact completeness. Return JSON with integer score and brief reason. Do not infer facts."},
                {"role": "user", "content": json.dumps(lead.as_dict(), ensure_ascii=False)},
            ],
        },
        timeout=20,
    )
    response.raise_for_status()
    parsed = json.loads(response.json()["choices"][0]["message"]["content"])
    score = max(0, min(100, int(parsed["score"])))
    reason = re.sub(r"\\s+", " ", str(parsed.get("reason", "Scored from lead message."))).strip()[:240]
    return Qualification(score, classification_for(score), reason or "Scored from lead message.", "openai-compatible")
