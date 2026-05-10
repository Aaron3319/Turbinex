#routers/message.py
import logging
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
from database import get_db_session
from repositories.conversation import ConversationRepository
from repositories.message import MessageRepository

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/messages")
DBSessionDep = Annotated[AsyncSession, Depends(get_db_session)]

def get_current_user_id(request: Request) -> str:
    logger.info("Getting the current user id...")
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user_id
UserIdDep = Annotated[str, Depends(get_current_user_id)]


@router.get("/{conversation_id}")
async def get_messages(conversation_id: str, dbsession: DBSessionDep, user_id: UserIdDep):
    logger.info("Getting the messages...")
    convo = await ConversationRepository(dbsession).read_by_id(conversation_id, user_id)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = await MessageRepository(dbsession).read_by_conversation(conversation_id)
    return [
        {
            "role": msg.role,
            "content": msg.content
        }
        for msg in msgs
    ]