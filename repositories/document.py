import logging
from sqlalchemy import select, or_
from models.user_document import UserDocument

logger = logging.getLogger(__name__)

class DocumentRepository:
    def __init__(self, session):
        self.session = session

    async def create(self, user_id: str, title: str, content: str):
        doc = UserDocument(
            user_id=user_id,
            title=title,
            content=content
        )
        self.session.add(doc)
        await self.session.commit()
        await self.session.refresh(doc)
        return doc

    async def read_all(self, user_id: str):
        result = await self.session.execute(
            select(UserDocument)
            .where(UserDocument.user_id == user_id)
            .order_by(UserDocument.created_at.desc())
        )
        return result.scalars().all()

    async def search(self, user_id: str, query: str, limit: int = 3):
        words = [w.strip() for w in query.split() if len(w.strip()) >= 2]
        if not words:
            return []
        conditions = []
        for word in words:
            pattern = f"%{word}%"
            conditions.append(UserDocument.title.ilike(pattern))
            conditions.append(UserDocument.content.ilike(pattern))
        result = await self.session.execute(
            select(UserDocument)
            .where(
                UserDocument.user_id == user_id,
                or_(*conditions)
            )
            .limit(limit)
        )
        return result.scalars().all()