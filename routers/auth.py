#routers/auth.py
from fastapi import APIRouter, Depends, Request, HTTPException
from schemas.auth import RegisterRequest, LoginRequest
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
from database import get_db_session
from services.auth import AuthService
from repositories.user import UserRepository

router = APIRouter(prefix="/auth", tags=["auth"])
DBSessionDep = Annotated[AsyncSession, Depends(get_db_session)]

@router.post("/login")
async def login(
    payload: LoginRequest,
    request: Request,
    dbsession: DBSessionDep
):
    service = AuthService(dbsession)
    user, error = await service.login(payload.email.lower(), payload.password)
    if error:
        return {"ok": False, "error": error}
    request.session["user_id"] = str(user.id)
    return {
        "ok": True,
        "user": {
            "id": str(user.id),
            "email": user.email
        }
    }

@router.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return {"ok": True}

@router.get("/me")
async def me(
    request: Request,
    dbsession: DBSessionDep
):
    user_id = request.session.get("user_id")
    if not user_id:
        return {"logged_in": False}
    user = await UserRepository(dbsession).read_by_id(user_id)
    if not user:
        request.session.clear()
        return {"logged_in": False}
    return {
        "logged_in": True,
        "user": {
            "id": str(user.id),
            "email": user.email
        }
    }

@router.post("/register")
async def register(
    payload: RegisterRequest,
    request: Request,
    dbsession: DBSessionDep
):
    service = AuthService(dbsession)
    user, error = await service.register(payload.email.lower(), payload.password)
    if error:
        return {"ok": False, "error": error}
    request.session["user_id"] = str(user.id)
    return {
        "ok": True,
        "user": {
            "id": str(user.id),
            "email": user.email
        }
    }

@router.put("/personality")
async def update_personality(
    request: Request,
    mode: str,
    dbsession: DBSessionDep
):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401)
    user = await UserRepository(dbsession).read_by_id(user_id)
    user.personality_mode = mode
    await dbsession.commit()
    return {"ok": True}