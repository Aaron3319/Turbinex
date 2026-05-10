#repositories/conversation.py
import logging
from models.conversation import Conversation
from sqlalchemy import desc, select

logger = logging.getLogger(__name__)

class ConversationRepository:
    def __init__(self, session):
        logger.info("Initing the conversation repository...")
        self.session = session

    async def create(self, user_id):
        logger.info("Creating the conversation...")
        convo = Conversation(user_id=user_id)
        self.session.add(convo)
        await self.session.commit()
        await self.session.refresh(convo)
        return convo
    
    async def read_by_id(self, conversation_id, user_id):
        logger.info("Reading the conversation...")
        result = await self.session.execute(select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id
            )
        )
        return result.scalar_one_or_none()

    async def read_all(self, user_id):
        logger.info("Reading all conversations...")
        result = await self.session.execute(select(Conversation)
            .where(Conversation.user_id==user_id)
            .order_by(desc(Conversation.last_message_at))
        )
        return result.scalars().all()
    
    async def update_summary(self, conversation, summary: str, summarized_message_count: int):
        logger.info("Updating the summary...")
        conversation.summary = summary
        conversation.summarized_message_count = summarized_message_count
        await self.session.commit()
        await self.session.refresh(conversation)
        return conversation