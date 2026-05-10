import logging
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
from database import get_db_session
from schemas.document import CreateDocumentRequest
from repositories.document import DocumentRepository

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["documents"])
DBSessionDep = Annotated[AsyncSession, Depends(get_db_session)]

def get_current_user_id(request: Request) -> str:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user_id
UserIdDep = Annotated[str, Depends(get_current_user_id)]

@router.post("/")
async def create_document(
    payload: CreateDocumentRequest,
    dbsession: DBSessionDep,
    user_id: UserIdDep
):
    doc = await DocumentRepository(dbsession).create(
        user_id=user_id,
        title=payload.title,
        content=payload.content
    )
    return {
        "ok": True,
        "document": {
            "id": str(doc.id),
            "title": doc.title,
            "created_at": doc.created_at.isoformat()
        }
    }

@router.get("/")
async def get_documents(
    dbsession: DBSessionDep,
    user_id: UserIdDep
):
    docs = await DocumentRepository(dbsession).read_all(user_id)
    return [
        {
            "id": str(doc.id),
            "title": doc.title,
            "created_at": doc.created_at.isoformat()
        }
        for doc in docs
    ]