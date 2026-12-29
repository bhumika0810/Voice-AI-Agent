import json

from app.config import ROOT
from app.schemas import Extraction


def test_samples_match_the_schema():
    lines = (ROOT / "data/finetune.jsonl").read_text().splitlines()
    assert len(lines) == 10
    samples = []
    for line in lines:
        roles = [m["role"] for m in json.loads(line)["messages"]]
        assert roles == ["system", "user", "assistant"]
        samples.append(Extraction.model_validate_json(json.loads(line)["messages"][2]["content"]))
    assert {s.language for s in samples} == {"en", "hi", "hinglish"}
    assert len({s.intent for s in samples}) >= 5
