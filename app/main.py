from fastapi import FastAPI
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from app.services.camera_setup import apply_camera_settings
from app.services.captures import clear_captures_dir

# Routers
from app.routes.health import router as health_router
from app.routes.generate import router as generate_router


load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Clear any previous captures and apply camera defaults
    clear_captures_dir()
    apply_camera_settings()
    yield


app = FastAPI(title="LangGraph FastAPI Template", lifespan=lifespan)


@app.get("/")
async def root():
    return {"app": "langgraph-template", "status": "ok"}


# Include route modules
app.include_router(health_router)
app.include_router(generate_router)


