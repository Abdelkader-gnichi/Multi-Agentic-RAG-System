"""
Conversation repository: persists conversation sessions and turns to PostgreSQL.
Redis session store remains the hot cache for LLM context retrieval.
This repository is the long-term storage layer.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.conversation import Conversation, ConversationTurn


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_or_create_conversation(
        self,
        session_id: str,
        user_id: str,
    ) -> Conversation:
        """Return the Conversation row, creating it if needed."""
        sid = uuid.UUID(session_id)
        result = await self._session.execute(
            select(Conversation).where(Conversation.session_id == sid)
        )
        conv = result.scalar_one_or_none()
        if conv is None:
            conv = Conversation(
                session_id=sid,
                user_id=uuid.UUID(user_id),
            )
            self._session.add(conv)
            await self._session.flush()
        return conv

    async def append_turn(
        self,
        session_id: str,
        user_id: str,
        role: str,
        content: str,
        citations: list | None = None,
    ) -> ConversationTurn:
        """Append a single turn and increment the conversation turn counter."""
        conv = await self.get_or_create_conversation(session_id, user_id)

        turn = ConversationTurn(
            session_id=conv.session_id,
            role=role,
            content=content,
            citations=citations or [],
        )
        self._session.add(turn)
        conv.turn_count += 1
        await self._session.flush()
        return turn

    async def get_turns(
        self,
        session_id: str,
        user_id: str,
        limit: int = 100,
    ) -> list[ConversationTurn]:
        """Return ordered turns for a session (user must own it)."""
        sid = uuid.UUID(session_id)
        uid = uuid.UUID(user_id)
        result = await self._session.execute(
            select(ConversationTurn)
            .join(Conversation, Conversation.session_id == ConversationTurn.session_id)
            .where(
                ConversationTurn.session_id == sid,
                Conversation.user_id == uid,
            )
            .order_by(ConversationTurn.created_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def delete_conversation(self, session_id: str, user_id: str) -> bool:
        """Delete a conversation and all its turns. Returns True if deleted."""
        sid = uuid.UUID(session_id)
        uid = uuid.UUID(user_id)
        result = await self._session.execute(
            select(Conversation).where(
                Conversation.session_id == sid,
                Conversation.user_id == uid,
            )
        )
        conv = result.scalar_one_or_none()
        if conv is None:
            return False
        await self._session.delete(conv)
        await self._session.flush()
        return True

    async def mark_ended(self, session_id: str) -> None:
        sid = uuid.UUID(session_id)
        result = await self._session.execute(
            select(Conversation).where(Conversation.session_id == sid)
        )
        conv = result.scalar_one_or_none()
        if conv:
            conv.ended_at = datetime.now(tz=timezone.utc)
            await self._session.flush()
