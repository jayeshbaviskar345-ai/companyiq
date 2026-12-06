"""SQLite persistence for dataset-scoped analyst conversations and messages."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Iterator

from app.schemas.chat import (
    ChatMessage,
    ConversationHistoryResponse,
    ConversationListResponse,
    ConversationSummary,
)

_CONVERSATION_ID = re.compile(r"^[a-f0-9]{32}$")


class ConversationRepository:
    """Persist ordered chat transcripts in the same local SQLite DB as dataset metadata."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def _connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT PRIMARY KEY,
                dataset_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                message_count INTEGER NOT NULL DEFAULT 0
            )"""
        )
        connection.execute(
            """CREATE INDEX IF NOT EXISTS idx_conversations_dataset_updated
               ON conversations(dataset_id, updated_at DESC)"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS conversation_messages (
                message_id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE INDEX IF NOT EXISTS idx_conversation_messages_order
               ON conversation_messages(conversation_id, created_at, message_id)"""
        )
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def list_for_dataset(self, dataset_id: str, limit: int = 50) -> ConversationListResponse:
        """List newest conversations belonging only to the supplied dataset."""

        with self._connection() as connection:
            total_row = connection.execute(
                "SELECT COUNT(*) FROM conversations WHERE dataset_id = ?", (dataset_id,)
            ).fetchone()
            rows = connection.execute(
                """SELECT c.conversation_id, c.dataset_id, c.title, c.created_at,
                          c.updated_at, c.message_count,
                          (SELECT m.content FROM conversation_messages AS m
                           WHERE m.conversation_id = c.conversation_id
                           ORDER BY m.created_at DESC, m.message_id DESC LIMIT 1)
                   FROM conversations AS c
                   WHERE c.dataset_id = ?
                   ORDER BY c.updated_at DESC, c.conversation_id ASC
                   LIMIT ?""",
                (dataset_id, limit),
            ).fetchall()
        items = [
            ConversationSummary(
                conversation_id=str(row[0]),
                dataset_id=str(row[1]),
                title=str(row[2]),
                created_at=datetime.fromisoformat(str(row[3])),
                updated_at=datetime.fromisoformat(str(row[4])),
                message_count=int(row[5]),
                last_message=str(row[6])[:500] if row[6] is not None else None,
            )
            for row in rows
        ]
        return ConversationListResponse(dataset_id=dataset_id, total=int(total_row[0]), items=items)

    def get_history(
        self, dataset_id: str, conversation_id: str
    ) -> ConversationHistoryResponse | None:
        """Return one transcript only when both dataset and conversation IDs match."""

        if not _CONVERSATION_ID.fullmatch(conversation_id):
            return None
        with self._connection() as connection:
            conversation = connection.execute(
                """SELECT conversation_id, dataset_id, title, created_at, updated_at
                   FROM conversations WHERE dataset_id = ? AND conversation_id = ?""",
                (dataset_id, conversation_id),
            ).fetchone()
            if conversation is None:
                return None
            rows = connection.execute(
                """SELECT message_id, role, content, created_at, payload_json
                   FROM conversation_messages WHERE conversation_id = ?
                   ORDER BY created_at ASC, message_id ASC""",
                (conversation_id,),
            ).fetchall()
        messages = [self._message_from_row(row) for row in rows]
        return ConversationHistoryResponse(
            dataset_id=str(conversation[1]),
            conversation_id=str(conversation[0]),
            title=str(conversation[2]),
            created_at=datetime.fromisoformat(str(conversation[3])),
            updated_at=datetime.fromisoformat(str(conversation[4])),
            messages=messages,
        )

    def save_exchange(
        self,
        dataset_id: str,
        conversation_id: str | None,
        question: str,
        assistant_message: ChatMessage,
    ) -> tuple[str, ChatMessage, ChatMessage]:
        """Atomically create/extend a conversation and store both sides of one exchange."""

        with self._connection() as connection:
            if conversation_id is None:
                saved_conversation_id = uuid.uuid4().hex
                title = " ".join(question.split())[:120] or "New conversation"
                now = datetime.now(UTC).isoformat()
                connection.execute(
                    """INSERT INTO conversations
                       (conversation_id, dataset_id, title, created_at, updated_at, message_count)
                       VALUES (?, ?, ?, ?, ?, 0)""",
                    (saved_conversation_id, dataset_id, title, now, now),
                )
            else:
                row = connection.execute(
                    "SELECT conversation_id FROM conversations WHERE dataset_id = ? AND conversation_id = ?",
                    (dataset_id, conversation_id),
                ).fetchone()
                if row is None:
                    raise LookupError("Conversation not found for this dataset")
                saved_conversation_id = conversation_id

            user_created_at = datetime.now(UTC)
            if user_created_at >= assistant_message.created_at:
                user_created_at = assistant_message.created_at - timedelta(microseconds=1)
            user_message = ChatMessage(
                message_id=uuid.uuid4().hex,
                role="user",
                content=question,
                created_at=user_created_at,
            )
            self._insert_message(connection, saved_conversation_id, user_message)
            self._insert_message(connection, saved_conversation_id, assistant_message)
            connection.execute(
                """UPDATE conversations SET updated_at = ?, message_count = message_count + 2
                   WHERE dataset_id = ? AND conversation_id = ?""",
                (assistant_message.created_at.isoformat(), dataset_id, saved_conversation_id),
            )
        return saved_conversation_id, user_message, assistant_message

    def delete(self, dataset_id: str, conversation_id: str) -> bool:
        """Delete a conversation only under its associated dataset; messages cascade."""

        if not _CONVERSATION_ID.fullmatch(conversation_id):
            return False
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM conversations WHERE dataset_id = ? AND conversation_id = ?",
                (dataset_id, conversation_id),
            )
            return cursor.rowcount > 0

    def delete_for_dataset(self, dataset_id: str) -> int:
        """Remove transcripts for a dataset that is being deleted."""

        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM conversations WHERE dataset_id = ?", (dataset_id,))
            return cursor.rowcount

    @classmethod
    def _insert_message(
        cls, connection: sqlite3.Connection, conversation_id: str, message: ChatMessage
    ) -> None:
        payload = message.model_dump(mode="json", exclude={"message_id", "role", "content", "created_at"})
        connection.execute(
            """INSERT INTO conversation_messages
               (message_id, conversation_id, role, content, created_at, payload_json)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                message.message_id,
                conversation_id,
                message.role,
                message.content,
                message.created_at.isoformat(),
                json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
            ),
        )

    @staticmethod
    def _message_from_row(row: tuple[object, ...]) -> ChatMessage:
        payload = json.loads(str(row[4]))
        return ChatMessage(
            message_id=str(row[0]),
            role=str(row[1]),  # validated against the schema's Literal
            content=str(row[2]),
            created_at=datetime.fromisoformat(str(row[3])),
            **payload,
        )
