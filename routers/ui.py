from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["ui"])
templates = Jinja2Templates(directory="templates")

@router.get("/")
async def root():
    return JSONResponse(content={"message": "API running"})

@router.get("/ui")
async def ui():
    return templates.TemplateResponse("index.html", {"request": {}})