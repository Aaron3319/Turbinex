#main.py
import logging, os
from dotenv import load_dotenv
from core.logging import setup_logging
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
from routers import chat, conversation, message, auth, document
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.requests import Request

setup_logging()
load_dotenv()
logger = logging.getLogger("request")
app = FastAPI()
app.add_middleware(
    SessionMiddleware,
    secret_key = os.getenv("SESSION_SECRET_KEY", "dev-secret-key"),
    same_site = "lax",
    https_only = False
)
app.include_router(chat.router)
app.include_router(conversation.router)
app.include_router(message.router)
app.include_router(auth.router)
app.include_router(document.router)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"Incoming request: {request.method} {request.url}")
    try:
        response = await call_next(request)
    except Exception as e:
        logger.exception("Unhandled error")
        raise
    logger.info(f"Response status: {response.status_code}")
    return response

@app.get("/chat-ui")
async def chat_ui(request: Request):
    logger.info("Into the chat UI template...")
    return templates.TemplateResponse(
        request=request, 
        name="chat.html", 
        context={"request": request}
    )

@app.on_event("startup")
async def on_startup():
    logger.info("🚀 App starting...")