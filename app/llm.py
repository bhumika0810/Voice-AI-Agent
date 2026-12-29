"""Model calls through LangChain. Every caller gets (result, error) and never an exception."""
import logging
import time

from groq import BadRequestError, RateLimitError
from langchain_core.globals import set_llm_cache
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import BaseModel

from app import fake_model
from app.config import ROOT, setting

log = logging.getLogger(__name__)
TRIES = 2              # the first try and one retry
EMPTY_RETRIES = 2      # extra tries when Groq sends back nothing at all
RATE_LIMIT_WAITS = [2, 5, 10, 20]  # seconds; the free tier is small


def ask(prompt: ChatPromptTemplate, schema: type[BaseModel], inputs: dict, fault: bool = False, effort: str = "low"):
    """Return (validated object, None) or (None, "why it failed")."""
    chain = _chain(prompt, schema, effort)
    if fault:
        chain = RunnableLambda(_simulated_timeout, name="FAULT INJECTED: LLM timeout")
    error, failures, empty_replies = None, 0, 0
    while failures < TRIES:
        try:
            return _with_backoff(chain, inputs), None
        except Exception as e:  # timeout, outage or invalid output: all end the same safe way
            error = f"{type(e).__name__}: {str(e)[:150]}"
            log.warning("Model call failed: %s", error)
            if _is_empty_reply(e) and empty_replies < EMPTY_RETRIES:
                empty_replies += 1
            else:
                failures += 1
    return None, error


def _chain(prompt: ChatPromptTemplate, schema: type[BaseModel], effort: str = "low") -> Runnable:
    provider = setting("LLM_PROVIDER", "groq")
    if provider == "fake":
        return RunnableLambda(fake_model.answer_for(schema), name="Offline fake model")
    if provider != "groq":
        raise ValueError(f"Unknown LLM_PROVIDER: {provider}")

    from langchain_community.cache import SQLiteCache
    from langchain_groq import ChatGroq

    (ROOT / ".cache").mkdir(exist_ok=True)
    set_llm_cache(SQLiteCache(str(ROOT / ".cache/llm.db")))  # the same question costs one real call
    model = ChatGroq(model=setting("LLM_MODEL", "openai/gpt-oss-120b"), temperature=0, reasoning_effort=effort,
                     timeout=float(setting("LLM_TIMEOUT_SECONDS", "20")), max_retries=0)  # we do the retries
    return prompt | model.with_structured_output(schema, method="json_schema", strict=True)


def _with_backoff(chain: Runnable, inputs: dict):
    """A 429 means "slow down", not "failed", so it does not use up the one retry."""
    for wait in RATE_LIMIT_WAITS:
        try:
            return chain.invoke(inputs)
        except RateLimitError as e:
            asked = e.response.headers.get("retry-after", "")
            time.sleep(min(float(asked), 30) if asked.replace(".", "", 1).isdigit() else wait)
    return chain.invoke(inputs)


def _is_empty_reply(e: Exception) -> bool:
    """Groq now and then generates nothing and reports it as invalid JSON. The same request usually works next time."""
    if not isinstance(e, BadRequestError) or not isinstance(e.body, dict):
        return False
    details = e.body.get("error") or {}
    return details.get("code") == "json_validate_failed" and not details.get("failed_generation")


def _simulated_timeout(_inputs: dict):
    raise TimeoutError("simulated by the FAULT_LLM_TIMEOUT flag")
