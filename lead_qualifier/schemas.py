from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class NormalizedLead:
    name: str
    email: str | None
    phone: str | None
    message: str
    source: str

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "email": self.email, "phone": self.phone, "message": self.message, "source": self.source}


def normalize_lead(payload: Any) -> tuple[NormalizedLead | None, list[str]]:
    if not isinstance(payload, dict):
        return None, ["The request body must be a JSON object."]

    def clean(field: str, limit: int) -> str:
        value = payload.get(field, "")
        return str(value).strip()[:limit] if value is not None else ""

    name, email = clean("name", 120), clean("email", 254).lower()
    raw_phone, message = clean("phone", 40), clean("message", 5000)
    source = clean("source", 80) or "website"
    issues: list[str] = []
    if not name:
        issues.append("Name is required.")
    if not message:
        issues.append("Message is required.")
    if email and (email.count("@") != 1 or "." not in email.rsplit("@", 1)[-1] or any(c.isspace() for c in email)):
        issues.append("Email must be a valid email address.")
        email = ""
    digits = "".join(c for c in raw_phone if c.isdigit())
    phone = "+" + digits if digits else ""
    if raw_phone and not 7 <= len(digits) <= 15:
        issues.append("Phone must contain 7 to 15 digits.")
        phone = ""
    if not email and not phone:
        issues.append("Provide at least one valid deduplication field: email or phone.")
    if issues:
        return None, issues
    return NormalizedLead(name, email or None, phone or None, message, source), []
