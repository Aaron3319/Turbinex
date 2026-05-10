#routers/chat.py
import logging
from fastapi import APIRouter, Depends, Request, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db_session
from fastapi.responses import RedirectResponse
from services.chat import ChatService
from models.chat import ChatMessage

logger = logging.getLogger(__name__)
router = APIRouter()
DBSessionDep = Annotated[AsyncSession, Depends(get_db_session)]

def get_current_user_id(request: Request) -> str:
    logger.info("Getting the current user id...")
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user_id
UserIdDep = Annotated[str, Depends(get_current_user_id)]

@router.get("/")
async def page_to_docs():
    logger.info("Redirecting to docs...")
    return RedirectResponse(url="/docs")

@router.post("/chat-stream")
async def chat_stream_endpoint(
    request: ChatMessage,
    background_tasks: BackgroundTasks,
    dbsession: DBSessionDep,
    user_id: UserIdDep
):
    logger.info("Into the chat stream endpoint...")
    service = ChatService(dbsession)
    conversation = await service.prepare_conversation(
        user_id=user_id,
        message=request.message,
        conversation_id=request.conversation_id
    )
    generator = service.chat_stream(
        request.message,
        conversation.id,
        user_id,
        background_tasks
    )
    return StreamingResponse(
        generator,
        media_type="text/plain; charset=utf-8",
        headers={
            "X-Conversation-Id": str(conversation.id)
        }
    )