import re
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Consignment, TrackingEvent

SupportIntent = Literal["conversation", "shipment_info", "needs_staff", "clarify"]

STATUS_MEANINGS = {
    "REQUESTED": "Your request is waiting for CargoConnect staff to review it.",
    "CONFIRMED": "CargoConnect has accepted the shipment request.",
    "GOODS_RECEIVED": "CargoConnect has recorded receipt of the goods.",
    "PROCESSING": "The goods are being handled or prepared for transport.",
    "IN_TRANSIT": "The shipment is moving between locations.",
    "OUT_FOR_DELIVERY": "The shipment is on its final delivery route.",
    "DELIVERED": "CargoConnect has recorded the shipment as delivered.",
    "DELAYED": "A delay has been recorded. Please contact staff for case-specific help.",
    "CANCELLED": "The shipment has been recorded as cancelled.",
}

ISSUE_PHRASES = (
    "not arrived",
    "not delivered",
    "not received",
    "has not arrived",
    "hasnt arrived",
    "never arrived",
    "never received",
    "still waiting",
    "change address",
    "address change",
    "change destination",
    "change delivery address",
    "talk to someone",
    "speak to someone",
    "speak to a person",
    "talk to a person",
    "human support",
    "customer service",
    "contact support",
    "contact customer service",
    "speak to staff",
    "talk to staff",
    "help from staff",
    "help from someone",
    "someone help me",
)

ISSUE_WORDS = (
    "problem",
    "issue",
    "delay",
    "delayed",
    "late",
    "damaged",
    "damage",
    "missing",
    "lost",
    "stolen",
    "theft",
    "accident",
    "unsafe",
    "wrong",
    "complaint",
    "cancel",
    "cancelled",
    "canceled",
    "cancellation",
    "broken",
    "refund",
    "compensation",
    "claim",
    "insurance",
    "urgent",
    "emergency",
    "asap",
    "staff",
    "admin",
    "agent",
    "representative",
    "human",
)

STATUS_QUESTION_TERMS = (
    "status",
    "track",
    "tracking",
    "where",
    "location",
    "progress",
    "update",
)

CONVERSATION_PATTERNS = (
    r"^(hi|hello|hey)(\s+there)?[!.?, ]*$",
    r"^(good morning|good afternoon|good evening)[!.?, ]*$",
    r"^(how are you|how is your day)[!.?, ]*$",
    r"^(thanks|thank you|thx|cheers)[!.?, ]*$",
    r"^(no problem|no worries|you are welcome)[!.?, ]*$",
    r"^(bye|goodbye|see you)[!.?, ]*$",
    r"^(who are you|what can you do)[?!. ]*$",
)


def _contains_phrase(text: str, phrase: str) -> bool:
    return re.search(rf"\b{re.escape(phrase)}\b", text) is not None


def _has_escalation_signal(text: str) -> bool:
    if any(_contains_phrase(text, phrase) for phrase in ISSUE_PHRASES):
        return True

    for word in ISSUE_WORDS:
        match = re.search(rf"\b{re.escape(word)}s?\b", text)
        if not match:
            continue
        prefix = text[: match.start()]
        if re.search(r"\b(no|not|never|without)\s+(?:(any|a|an|the)\s+)?$", prefix):
            continue
        return True
    return False


def answer_support_question(
    question: str,
    consignment: Consignment | None,
    db: Session,
) -> tuple[str, SupportIntent]:
    normalized = " ".join(re.sub(r"[^a-z0-9\s]", " ", question.casefold()).split())
    if any(
        _contains_phrase(normalized, phrase)
        for phrase in ("issue resolved", "problem resolved", "issue is fixed", "problem is fixed")
    ):
        return (
            "I’m glad that’s been resolved. If you need anything else, just ask.",
            "conversation",
        )

    if any(term in normalized for term in ("meaning", "what does", "explain")):
        for status, meaning in STATUS_MEANINGS.items():
            if _contains_phrase(normalized, status.casefold().replace("_", " ")):
                return (
                    f"{status.replace('_', ' ')} means: {meaning}",
                    "shipment_info",
                )

    if _has_escalation_signal(normalized):
        return "", "needs_staff"

    if any(_contains_phrase(normalized, term) for term in STATUS_QUESTION_TERMS):
        if consignment is None:
            return (
                "I can look up recorded progress for your own shipment. Select a shipment above, then ask again. Updates are recorded by staff, not live GPS.",
                "shipment_info",
            )
        event = db.scalar(
            select(TrackingEvent)
            .where(TrackingEvent.consignment_id == consignment.id)
            .order_by(TrackingEvent.created_at.desc(), TrackingEvent.id.desc())
            .limit(1)
        )
        meaning = STATUS_MEANINGS.get(consignment.status, "Staff have recorded a shipment update.")
        if event:
            return (
                (
                    f"Your shipment {consignment.tracking_number} is "
                    f"{consignment.status.replace('_', ' ')}. {meaning} "
                    f"Latest recorded update: {event.location} — {event.description}. "
                    "This is staff-recorded progress, not live GPS."
                ),
                "shipment_info",
            )
        return (
            f"Your shipment is currently {consignment.status.replace('_', ' ')}. {meaning}",
            "shipment_info",
        )

    if any(re.search(pattern, normalized) for pattern in CONVERSATION_PATTERNS):
        if normalized.startswith(("thanks", "thank you", "thx", "cheers")):
            return (
                "You’re welcome! I’m here if you have another shipment question.",
                "conversation",
            )
        if normalized.startswith(("bye", "goodbye", "see you")):
            return ("Goodbye! Contact us again if you need help.", "conversation")
        if normalized.startswith(("who are you", "what can you do")):
            return (
                "I’m CargoConnect’s automated support assistant. I can explain shipment statuses, look up your recorded shipment progress, or pass a shipment issue to staff.",
                "conversation",
            )
        return (
            "Hello! I can help with shipment updates or pass an issue to CargoConnect staff. What would you like to know?",
            "conversation",
        )

    if any(term in normalized for term in ("meaning", "what does", "explain")) and consignment:
        meaning = STATUS_MEANINGS.get(consignment.status)
        if meaning:
            return (
                f"The current status is {consignment.status.replace('_', ' ')}. {meaning}",
                "shipment_info",
            )

    return (
        "I’m not sure I understood that. Could you tell me which shipment you mean and what you need help with? I’ll only send a message to staff when you describe an issue or ask to speak with them.",
        "clarify",
    )
