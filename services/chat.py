#services/chat.py
import logging, json, httpx
from fastapi import BackgroundTasks
from repositories.conversation import ConversationRepository
from repositories.message import MessageRepository
from repositories.document import DocumentRepository
from repositories.user import UserRepository
from textwrap import dedent
from database import async_session

logger = logging.getLogger(__name__)

def build_personality_prompt(mode: str) -> str:
    if mode == "precise":
        return "You are precise, concise, and avoid speculation."
    if mode == "creative":
        return "You are creative, expressive, and explore ideas broadly."
    if mode == "socratic":
        return "You guide the user by asking insightful questions."
    if mode == "technical":
        return "You are highly technical, structured, and engineering-focused."
    return "You are balanced, clear, and helpful."

def get_llm_options(mode: str):
    if mode == "precise":
        return {"temperature": 0.2, "top_p": 0.8}
    if mode == "creative":
        return {"temperature": 1.0, "top_p": 0.95}
    if mode == "technical":
        return {"temperature": 0.3, "top_p": 0.85}
    if mode == "socratic":
        return {"temperature": 0.6, "top_p": 0.9}
    return {"temperature": 0.7, "top_p": 0.9}

class ChatService:
    def __init__(self, session):
        logger.info("Initing the chat service...")
        self.session = session
        self.convo_repository = ConversationRepository(session)
        self.msg_repository = MessageRepository(session)

    async def prepare_conversation(self, user_id: str, message: str, conversation_id=None):
        logger.info("Preparing the conversaion...")
        if not conversation_id:
            conversation = await self.convo_repository.create(user_id)
            conversation.title = message[:20]
            await self.session.commit()
        else:
            conversation = await self.convo_repository.read_by_id(conversation_id, user_id)
            if not conversation:
                conversation = await self.convo_repository.create(user_id)
                conversation.title = message[:20]
                await self.session.commit()
        return conversation
    
    async def maybe_update_summary(self, conversation):
        logger.info("Looking whether to update the summary...")
        total_count = await self.msg_repository.count_by_conversation(conversation.id)
        SUMMARY_TRIGGER_COUNT = 20
        KEEP_RECENT_COUNT = 12
        if total_count <= SUMMARY_TRIGGER_COUNT:
            return
        messages_to_summarize = await self.msg_repository.read_messages_for_summary(
            conversation_id=conversation.id,
            already_summarized_count=conversation.summarized_message_count or 0,
            keep_recent=KEEP_RECENT_COUNT
        )
        if not messages_to_summarize:
            return
        old_summary = conversation.summary or ""
        lines = []
        for msg in messages_to_summarize:
            role = "User" if msg.role == "user" else "Assistant"
            lines.append(f"{role}: {msg.content}")
        raw_dialogue = "\n".join(lines)
        summary_prompt = dedent(f"""
            You are a structured memory summarizer for an AI assistant.
                   
            Your task:
            Merge the existing summary and the new conversation chunk into one updated structured memory.

            Rules:
            - Be concise but information-dense.
            - Preserve facts useful for future conversation.
            - Do not invent details.
            - Do not repeat the same information.
            - Return Markdown only.

            Required structure:

            ## User Goals
            - ...

            ## User Preferences
            - ...

            ## Project State
            - ...

            ## Technical Decisions
            - ...

            ## Open Problems
            - ...

            ## Next Actions
            - ...

            Existing summary:
            <existing_summary>
            {old_summary}
            </existing_summary>

            New conversation chunk:
            <new_conversation_chunk>
            {raw_dialogue}
            </new_conversation_chunk>

            Return only the updated structured summary.
            """).strip()
        summary_text = await self.generate_summary(summary_prompt)
        new_summarized_count = (conversation.summarized_message_count or 0) + len(messages_to_summarize)
        await self.convo_repository.update_summary(
            conversation=conversation,
            summary=summary_text,
            summarized_message_count=new_summarized_count
        )

    async def generate_summary(self, summary_prompt: str) -> str:
        logger.info("Generating the summary...")
        payload = {
            "model": "llama3",
            "messages": [
                {"role": "system", "content": "You summarize conversations into compact memory."},
                {"role": "user", "content": summary_prompt}
            ],
            "stream": False
        }
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                "http://localhost:11434/api/chat",
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "").strip()

    async def chat_stream(self, message: str, conversation_id, user_id, background_tasks: BackgroundTasks=None):
        logger.info("Creating the chat stream...")
        conversation = await self.convo_repository.read_by_id(conversation_id, user_id)
        if not conversation:
            logger.error(f"Conversation not found: {conversation_id}")
            raise Exception("Conversation not found")
        messages = []
        with open("prompt.txt", "r", encoding="utf-8") as prompt_file:
            system_prompt = prompt_file.read()
        user = await UserRepository(self.session).read_by_id(user_id)
        mode = getattr(user, "personality_mode", "balanced")
        personality = build_personality_prompt(mode)
        system_prompt = f"""
        {system_prompt}

        AI Personality:
        {personality}
        """.strip()
        rag_docs = await DocumentRepository(self.session).search(
            user_id=user_id,
            query=message,
            limit=3
        )
        if rag_docs:
            rag_block = "\n\n".join(
                f"Title: {doc.title}\nContent:\n{doc.content[:1500]}"
                for doc in rag_docs
            )
            rag_prompt = dedent(f"""
                Relevant user knowledge:
                <user_knowledge>
                {rag_block}
                </user_knowledge>

                Use this knowledge when it is relevant to the user's question.
                If it is not relevant, ignore it.
                """).strip()
            system_prompt = f"{system_prompt}\n\n{rag_prompt}"
        memory_summary = conversation.summary or ""
        if memory_summary:
            memory_block = dedent(f"""
                Conversation memory summary:
                {memory_summary}

                Use this summary as compressed long-term context.
                Prefer the summary for older context, and the recent messages for the latest details.
                """).strip()
            system_prompt = f"{system_prompt}\n\n{memory_block}"
        messages.append({"role": "system", "content": system_prompt})
        history = await self.msg_repository.read_recent_by_conversation(conversation.id, limit=12)
        messages.extend(
            {"role": msg.role, "content": msg.content}
            for msg in history
        )
        messages.append({"role": "user", "content": message})
        ai_reply = ""
        async with httpx.AsyncClient(timeout=None) as client:
            options = get_llm_options(mode)
            async with client.stream(
                "POST",
                "http://localhost:11434/api/chat",
                json={
                    "model": "llama3",
                    "messages": messages,
                    "stream": True,
                    "options": options
                }
            ) as response:
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    content = data.get("message", {}).get("content", "")
                    if content:
                        ai_reply += content
                        yield content
        if background_tasks:
            background_tasks.add_task(
                self.background_store_message_and_summary,
                message,
                ai_reply,
                conversation.id,
                user_id
            )
        else:
            await self.store_message_and_summary(message, ai_reply, conversation.id, user_id)
            
    async def background_store_message_and_summary(
            prompt_content,
            response_content,
            conversation_id,
            user_id: str
    ):
        async with async_session() as session:
            service = ChatService(session)
            try:
                await service.store_message_and_summary(
                    prompt_content,
                    response_content,
                    conversation_id,
                    user_id
                )
            except Exception:
                logger.exception("Background store message and summary failed...")
                await session.rollback()

    async def store_message_and_summary(self, prompt_content, response_content, conversation_id, user_id: str):
        logger.info("Storing the message and summary...")
        await self.msg_repository.create_message(conversation_id, "user", prompt_content)
        await self.msg_repository.create_message(conversation_id, "assistant", response_content)
        conversation = await self.convo_repository.read_by_id(conversation_id, user_id)
        if conversation:
            try:
                await self.maybe_update_summary(conversation)
            except Exception:
                logger.exception("Summary update failed")