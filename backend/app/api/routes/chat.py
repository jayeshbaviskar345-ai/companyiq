"""Dataset-scoped conversational analyst endpoints."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.schemas.chat import (
    ChatQuestionRequest,
    ChatTurnResponse,
    ConversationHistoryResponse,
    ConversationListResponse,
)
from app.services.chat_service import chat_service
from app.services.errors import DatasetServiceError

router = APIRouter(prefix="/datasets", tags=["dataset-chat"])


@router.post(
    "/{dataset_id}/chat",
    response_model=ChatTurnResponse,
    summary="Ask the AI Analyst about one dataset",
    description=(
        "Answer a question using bounded, deterministic analytics and evidence from the selected dataset. "
        "Conversation history is persisted and scoped to that dataset."
    ),
)
def post_chat(dataset_id: str, request: ChatQuestionRequest) -> ChatTurnResponse:
    """Return one validated Gemini answer and persist its user/assistant exchange."""

    try:
        return chat_service.answer(dataset_id, request.question, request.conversation_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.get(
    "/{dataset_id}/chat/{conversation_id}",
    response_model=ConversationHistoryResponse,
    summary="Retrieve one dataset conversation",
)
def get_chat_history(dataset_id: str, conversation_id: str) -> ConversationHistoryResponse:
    """Return an ordered transcript only for the dataset that owns the conversation."""

    try:
        return chat_service.history(dataset_id, conversation_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.get(
    "/{dataset_id}/conversations",
    response_model=ConversationListResponse,
    summary="List conversations for a dataset",
)
def list_conversations(
    dataset_id: str, limit: Annotated[int, Query(ge=1, le=100)] = 50
) -> ConversationListResponse:
    """Return recent conversations belonging to the selected stored dataset."""

    try:
        return chat_service.conversations(dataset_id, limit)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.delete(
    "/{dataset_id}/chat/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete one dataset conversation",
)
def delete_chat(dataset_id: str, conversation_id: str) -> Response:
    """Delete a transcript and its messages only within the supplied dataset scope."""

    try:
        chat_service.delete_conversation(dataset_id, conversation_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
