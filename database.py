#database.py
import os
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

load_dotenv()
database_url = os.getenv("DATABASE_URL")
engine = create_async_engine(database_url, echo=True)
async_session = async_sessionmaker(
    bind=engine, 
    class_=AsyncSession, 
    autocommit=False,
    autoflush=False,
    expire_on_commit=False
    )

async def get_db_session():
    async with async_session() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise

