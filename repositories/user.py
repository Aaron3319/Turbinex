#repositories/user.py
from sqlalchemy import select
from models.user import User

class UserRepository:
    def __init__(self, session):
        self.session = session

    async def create(self, email: str, password_hash: str):
        user = User(email=email, password_hash=password_hash)
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def read_by_id(self, user_id: str):
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def read_by_email(self, email: str):
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()