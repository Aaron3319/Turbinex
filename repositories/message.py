#repositories/message.py
import logging, uuid
from models.conversation import Conversation
from models.message import Message
from sqlalchemy import select, func
from datetime import datetime

logger = logging.getLogger(__name__)

class MessageRepository():
    def __init__(self, session):
        logger.info("Initing the message repository...")
        self.session = session
    
    async def create_message(self, conversation_id, role, content):
        logger.info("Creating the message...")
        msg = Message(
            id = uuid.uuid4(),
            conversation_id = conversation_id,
            role = role,
            content = content
        )
        self.session.add(msg)
        convo = await self.session.get(Conversation, conversation_id)
        if convo:
            convo.last_message_at = msg.created_at or datetime.utcnow()
        await self.session.commit()

    async def read_by_conversation(self, conversation_id):
        logger.info("Reading messages for conversation...")
        result = await self.session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
            )
        return result.scalars().all()
    
    async def read_recent_by_conversation(self, conversation_id, limit=12):
        logger.info("Reading recent messages for conversation...")
        result = await self.session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
        messages = result.scalars().all()
        return list(reversed(messages))
    
    async def count_by_conversation(self, conversation_id):
        logger.info("Counting messages of the conversation...")
        result = await self.session.execute(
            select(func.count())
            .select_from(Message)
            .where(Message.conversation_id == conversation_id)
        )
        return result.scalar_one()

    async def read_messages_for_summary(
        self,
        conversation_id,
        already_summarized_count: int,
        keep_recent: int = 12
    ):
        logger.info("Reading messages for summary...")
        """讀取『尚未摘要』且『不包含最近 keep_recent 條』的訊息，供摘要使用"""
        result = await self.session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
        all_messages = result.scalars().all()
        if len(all_messages) <= keep_recent:
            return []
        candidate_messages = all_messages[:-keep_recent]
        return candidate_messages[already_summarized_count:]