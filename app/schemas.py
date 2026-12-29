"""What the LLM must return. Every field is required, as strict JSON-schema mode demands; "unknown" is null."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Slot = Literal["09-11", "11-13", "14-16", "16-18"]


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: Literal["confirm", "cancel", "reschedule", "not_available", "give_details", "other"] = Field(
        description="not_available: they will not be home, but did not say cancel or reschedule")
    appliance: str | None
    problem: str | None = Field(description="What is wrong with the appliance, in short English")
    landmark: str | None = Field(description="Place near the address, as the customer said it")
    preferred_slot: Slot | None = Field(description="Only when the customer clearly chose this slot")
    slot_certainty: Literal["firm", "vague"] | None = Field(description="null when no time was mentioned")
    language: Literal["en", "hi", "hinglish"]
    urgency: Literal["low", "normal", "high"]
    safety_hazard: bool
    do_not_call: bool
    question: str | None = Field(description="A question that the customer asked, in English")
    needs_human: bool = Field(description="True only when the customer asks to speak to a person")
    reason: str = Field(description="One short line that explains this reading")


class FaqAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    found: bool = Field(description="True only when the passages answer this exact question")
    answer: str | None
    source: str | None = Field(description="Title of the passage used, copied exactly")
