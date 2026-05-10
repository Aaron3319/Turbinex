#services/auth.py
import os, base64, hashlib, hmac
from repositories.user import UserRepository

class AuthService:
    def __init__(self, session):
        self.session = session
        self.user_repository = UserRepository(session)

    async def login(self, email: str, password: str):
        user = await self.user_repository.read_by_email(email)
        if not user:
            return None, "Incorrect account or password"
        if not self.verify_password(password, user.password_hash):
            return None, "Incorrect account or password"
        return user, None
    
    async def register(self, email: str, password: str):
        existing_user = await self.user_repository.read_by_email(email)
        if existing_user:
            return None, "This Email has been registered"
        password_hash = self.hash_password(password)
        user = await self.user_repository.create(email=email, password_hash=password_hash)
        return user, None
    
    def verify_password(self, password: str, stored_hash: str) -> bool:
        try:
            salt_b64, hash_b64 = stored_hash.split("$")
            salt = base64.b64decode(salt_b64.encode())
            expected_hash = base64.b64decode(hash_b64.encode())
        except Exception:
            return False
        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            100_000
        )
        return hmac.compare_digest(actual_hash, expected_hash)

    def hash_password(self, password: str) -> str:
        salt = os.urandom(16)
        hashed = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            100_000
        )
        return f"{base64.b64encode(salt).decode()}${base64.b64encode(hashed).decode()}"