#models/conversation.py
import uuid
from sqlalchemy import Column, ForeignKey, String, DateTime, Text, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
from models.base import Base

class Conversation(Base):
    __tablename__ = "conversations"
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_message_at = Column(DateTime, default=datetime.utcnow)
    summary = Column(Text, nullable=True)
    summarized_message_count = Column(Integer, nullable=False, default=0)
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")