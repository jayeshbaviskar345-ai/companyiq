"""Strict request and response models for dataset-grounded analyst conversations."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.ai_insights import AIInsightEvidence


class ChatQuestionRequest(BaseModel):
    """A single bounded user question and optional dataset-scoped conversation ID."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(
        default=None,
        pattern=r"^[a-f0-9]{32}$",
        description="Omit to start a new conversation for this dataset.",
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Question must not be blank.")
        return normalized


class GroundedChatText(BaseModel):
    """One prose statement linked to CompanyIQ-calculated evidence."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1600)
    evidence_ids: list[str] = Field(min_length=1, max_length=10)


class ChatAnswerDraft(BaseModel):
    """Gemini response; verified figures are attached separately from generated prose."""

    model_config = ConfigDict(extra="forbid")

    summary: GroundedChatText
    facts: list[GroundedChatText] = Field(default_factory=list, max_length=10)
    possible_explanations: list[GroundedChatText] = Field(default_factory=list, max_length=6)
    recommended_actions: list[GroundedChatText] = Field(default_factory=list, max_length=6)
    missing_information: list[GroundedChatText] = Field(default_factory=list, max_length=6)


class ChatMessage(BaseModel):
    """A persisted transcript message with optional evidence-backed analyst sections."""

    model_config = ConfigDict(extra="forbid")

    message_id: str
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)
    created_at: datetime
    facts: list[GroundedChatText] = Field(default_factory=list)
    possible_explanations: list[GroundedChatText] = Field(default_factory=list)
    recommended_actions: list[GroundedChatText] = Field(default_factory=list)
    missing_information: list[GroundedChatText] = Field(default_factory=list)
    supporting_metrics: list[AIInsightEvidence] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ConversationSummary(BaseModel):
    """Dataset-scoped entry for the conversation history panel."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: str
    dataset_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = Field(ge=0)
    last_message: str | None = None


class ConversationListResponse(BaseModel):
    """Bounded conversation list for one dataset."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    total: int = Field(ge=0)
    items: list[ConversationSummary]


class ConversationHistoryResponse(BaseModel):
    """Ordered messages for one conversation belonging to one dataset."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    conversation_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessage]


class ChatTurnResponse(BaseModel):
    """The persisted user question and its grounded analyst response."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    conversation_id: str
    user_message: ChatMessage
    assistant_message: ChatMessage
    model: str
