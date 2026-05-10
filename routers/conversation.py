#routers/conversation.py
import logging
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
from database import get_db_session
from repositories.conversation import ConversationRepository
from services.chat import ChatService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/conversations")
DBSessionDep = Annotated[AsyncSession, Depends(get_db_session)]

def get_current_user_id(request: Request) -> str:
    logger.info("Getting the current user id...")
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user_id
UserIdDep = Annotated[str, Depends(get_current_user_id)]

@router.get("/")
async def get_conversations(dbsession: DBSessionDep, user_id: UserIdDep):
    logger.info("Getting the conversations...")
    conversations = await ConversationRepository(dbsession).read_all(user_id)
    return [
        {
            "id": str(convo.id),
            "title": convo.title or "New Chat",
            "created_at": convo.created_at.isoformat()
        }
        for convo in conversations
    ]

@router.post("/")
async def create_conversation(dbsession: DBSessionDep, user_id: UserIdDep):
    logger.info("Creating the conversation...")
    convo = await ConversationRepository(dbsession).create(user_id=user_id)
    return {
        "id": str(convo.id),
        "title": convo.title or "New Chat"
    }

@router.put("/{conversation_id}")
async def update_title(dbsession: DBSessionDep, conversation_id: str, title: str, user_id: UserIdDep):
    logger.info("Updating the title...")
    convo = await ConversationRepository(dbsession).read_by_id(conversation_id, user_id)
    if not convo:
        return {"error": "not found"}
    convo.title = title
    await dbsession.commit()
    return {"ok": True}

@router.delete("/{conversation_id}")
async def delete_conversation(dbsession: DBSessionDep, conversation_id: str, user_id: UserIdDep):
    logger.info("Deleting the conversation...")
    convo = await ConversationRepository(dbsession).read_by_id(conversation_id, user_id)
    if not convo:
        return {"error": "not found"}
    await dbsession.delete(convo)
    await dbsession.commit()
    return {"ok": True}

@router.get("/{conversation_id}/summary")
async def get_conversation_summary(
    conversation_id: str,
    dbsession: DBSessionDep,
    user_id: UserIdDep
):
    logger.info("Getting the conversation summary...")
    convo = await ConversationRepository(dbsession).read_by_id(conversation_id, user_id)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {
        "conversation_id": str(convo.id),
        "summary": convo.summary or "",
        "summarized_message_count": convo.summarized_message_count or 0
    }

@router.post("/{conversation_id}/summary/refresh")
async def refresh_conversation_summary(
    conversation_id: str,
    dbsession: DBSessionDep,
    user_id: UserIdDep
):
    logger.info("Refreshing the conversation summary...")
    convo = await ConversationRepository(dbsession).read_by_id(conversation_id, user_id)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found")
    service = ChatService(dbsession)
    # 強制重建 summary：從 0 開始摘要
    convo.summary = ""
    convo.summarized_message_count = 0
    await dbsession.commit()
    await dbsession.refresh(convo)
    await service.maybe_update_summary(convo)
    return {
        "ok": True,
        "conversation_id": str(convo.id),
        "summary": convo.summary or "",
        "summarized_message_count": convo.summarized_message_count or 0
    }