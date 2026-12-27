from app.auth import get_current_user
from fastapi import Depends
from app.routers.restaurants import router as restaurants_router
from app.mcp.server import mcp_app
from contextlib import asynccontextmanager
from app.routers.cart import router as cart_router
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.routers.auth import router as auth_router
from app.routers.orders import router as orders_router
from app.database import engine
from app.routers.eval import router as eval_router
from app.routers.chat import router as chat_router
from app.mcp.server import mcp, mcp_app
import app.mcp.tools

@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://twiggy-genie-oh37-c5oz94jch-laxmiprasanna188s-projects.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

# Register API routers
app.include_router(eval_router)
app.include_router(auth_router)
app.include_router(restaurants_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(chat_router)

@app.get("/")
def home():
    return {"message": "Twiggy Genie API is running"}


@app.get("/health/db")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "connected",
            "database": "Neon PostgreSQL",
        }

    except Exception:
        return {
            "status": "error",
            "message": "Database connection failed",
        }
@app.get("/api/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user),
):
    return {
        "message": "Authentication successful",
        "user": current_user,
    }
app.mount("/mcp", mcp_app)

