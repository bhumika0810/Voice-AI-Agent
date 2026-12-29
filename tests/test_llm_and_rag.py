import httpx
import pytest
from groq import BadRequestError, RateLimitError
from langchain_core.runnables import RunnableLambda

from app import llm, rag
from app.prompts import EXTRACT
from app.schemas import Extraction, FaqAnswer

INPUT = {"agent_line": "", "text": "yes"}


def use_chain(monkeypatch, results):
    """Make the model return or raise each result in turn. Returns the list of calls made."""
    calls = []

    def step(_):
        calls.append(1)
        result = results[min(len(calls), len(results)) - 1]
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr(llm, "_chain", lambda prompt, schema, effort: RunnableLambda(step))
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    return calls


def rate_limited():
    response = httpx.Response(429, request=httpx.Request("POST", "http://test"), headers={"retry-after": "1"})
    return RateLimitError("slow down", response=response, body=None)


def test_one_retry_then_success(monkeypatch):
    calls = use_chain(monkeypatch, [TimeoutError("slow"), "ok"])
    assert llm.ask(EXTRACT, Extraction, INPUT) == ("ok", None) and len(calls) == 2


def test_gives_up_after_one_retry(monkeypatch):
    calls = use_chain(monkeypatch, [ValueError("bad json")])
    result, error = llm.ask(EXTRACT, Extraction, INPUT)
    assert result is None and "bad json" in error and len(calls) == 2


def test_rate_limit_waits_and_does_not_use_up_the_retry(monkeypatch):
    calls = use_chain(monkeypatch, [rate_limited(), rate_limited(), TimeoutError("slow"), "ok"])
    assert llm.ask(EXTRACT, Extraction, INPUT) == ("ok", None) and len(calls) == 4


def rejected(generation):
    """Groq's 400 for output that does not fit the schema. An empty generation is a glitch on its side."""
    response = httpx.Response(400, request=httpx.Request("POST", "http://test"))
    return BadRequestError("Failed to validate JSON", response=response, body={
        "error": {"code": "json_validate_failed", "failed_generation": generation}})


def test_empty_replies_do_not_use_up_the_retry(monkeypatch):
    calls = use_chain(monkeypatch, [rejected(""), rejected(""), TimeoutError("slow"), "ok"])
    assert llm.ask(EXTRACT, Extraction, INPUT) == ("ok", None) and len(calls) == 4


def test_empty_replies_still_end(monkeypatch):
    calls = use_chain(monkeypatch, [rejected("")])
    result, error = llm.ask(EXTRACT, Extraction, INPUT)
    assert result is None and "BadRequestError" in error and len(calls) == 4


def test_wrong_output_gets_only_one_retry(monkeypatch):
    calls = use_chain(monkeypatch, [rejected('{"found": "maybe"}')])
    assert llm.ask(EXTRACT, Extraction, INPUT)[0] is None and len(calls) == 2


@pytest.mark.parametrize("schema", [Extraction, FaqAnswer])
def test_groq_request_uses_strict_schema(schema, monkeypatch):
    """Builds the real Groq request without sending it."""
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "not-a-real-key")
    monkeypatch.setattr(llm, "set_llm_cache", lambda cache: None)
    bound = llm._chain(EXTRACT, schema).steps[1]
    sent = bound.kwargs["response_format"]["json_schema"]
    assert sent["strict"] is True
    assert sent["schema"]["additionalProperties"] is False
    assert set(sent["schema"]["required"]) == set(schema.model_fields)


def test_faq_answers_only_what_is_written():
    assert "₹299" in rag.answer("What is the visit fee?")[0]
    assert rag.answer("How much will the repair cost?")[0] is None


def test_faq_uses_medium_effort(monkeypatch):
    """With low effort Groq often returned nothing for FAQ questions."""
    seen = []
    monkeypatch.setattr(rag, "ask", lambda *args, effort="low": seen.append(effort) or (None, "stop"))
    rag.answer("What is the visit fee?")
    assert seen == ["medium"]


def test_made_up_answers_are_rejected():
    found = [d for d in rag.load_passages() if d.metadata["title"] == "Visit fee"]
    ok = FaqAnswer(found=True, answer="The visit fee is ₹299.", source="Visit fee")
    assert rag.is_grounded(ok, found)
    assert not rag.is_grounded(ok.model_copy(update={"answer": "It is ₹500."}), found)
    assert not rag.is_grounded(ok.model_copy(update={"source": "Repair prices"}), found)
