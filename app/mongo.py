"""MongoDB: records of what was said and why. Every document carries call_id."""
from datetime import datetime, timezone
from functools import lru_cache

from pymongo import MongoClient

from app.config import setting


@lru_cache
def client() -> MongoClient:
    return MongoClient(setting("MONGO_URL"), serverSelectionTimeoutMS=5000)


def db():
    return client()[setting("MONGO_DB")]


def now():
    return datetime.now(timezone.utc)


def add_turn(call_id: str, visit_id: int, speaker: str, text: str) -> None:
    """One document per call; each turn is added to its list."""
    db().transcripts.update_one(
        {"call_id": call_id},
        {"$setOnInsert": {"visit_id": visit_id, "started_at": now()},
         "$push": {"turns": {"speaker": speaker, "text": text, "at": now()}}},
        upsert=True)


def save_extraction(call_id: str, text: str, model_output: dict | None, after_rules: dict, error: str | None) -> None:
    """Keep both what the model said and what we acted on after the keyword rules."""
    db().extractions.insert_one(
        {"call_id": call_id, "text": text, "model_output": model_output, "after_rules": after_rules,
         "error": error, "at": now()})


def log_decision(call_id: str | None, visit_id: int, decision: str, reason: str, sent_to_human: bool = False,
                 priority: str | None = None) -> None:
    db().decision_logs.insert_one(
        {"call_id": call_id, "visit_id": visit_id, "decision": decision, "reason": reason,
         "sent_to_human": sent_to_human, "priority": priority, "at": now()})


HUMAN_CASES = {"sent_to_human": True}  # the query for "cases sent to a human"


def human_cases() -> list[dict]:
    return list(db().decision_logs.find(HUMAN_CASES, {"_id": 0}).sort("at", 1))
