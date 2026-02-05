from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from gee_managers.gee_manager import initialize_gee
from database import engine, Base
import logging

from routers import auth, data, ui

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created")

    try:
        await initialize_gee()
    except:
        logger.warning("GEE not initialized on startup")
    yield

app = FastAPI(title="Marine Eco-Monitoring API", version="1.0.0", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/plots", StaticFiles(directory="plots"), name="plots")

app.include_router(auth.router)
app.include_router(data.router)
app.include_router(ui.router)

