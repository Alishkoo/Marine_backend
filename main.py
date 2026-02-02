from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from sqlalchemy.orm import Session
from data_manager import load_port_data
from forecast_manager import generate_forecast
from gee_manager import initialize_gee, fetch_satellite_data, generate_images
from database import engine, Base, get_db
from auth import authenticate_user, create_access_token, get_current_user, get_password_hash
from schemas.auth import UserCreate, User, Token, UserLogin
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from models.user import User as UserModel
import pandas as pd
import os
import logging

logger = logging.getLogger(__name__)

security = HTTPBearer()

def get_current_active_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    token = credentials.credentials
    user = get_current_user(token, db)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user

async def update_port_data(port: str):
    try:
        await initialize_gee()
        new_data = await fetch_satellite_data(port)
        if new_data:
            file_path = os.path.join("data", f"{port}_history.csv")
            new_df = pd.DataFrame(new_data)
            if os.path.exists(file_path):
                old_df = pd.read_csv(file_path)
                combined = pd.concat([old_df, new_df]).drop_duplicates(subset=['date'])
                combined.to_csv(file_path, index=False)
            else:
                new_df.to_csv(file_path, index=False)
            logger.info(f"Updated {port} with {len(new_data)} new entries")
        
        await generate_images(port)
        await generate_forecast(port)
        logger.info(f"Update completed for {port}")
    except Exception as e:
        logger.error(f"Update failed for {port}: {e}")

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
templates = Jinja2Templates(directory="templates")

@app.post("/auth/register", response_model=User)
def register(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(UserModel).filter(UserModel.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    db_user = db.query(UserModel).filter(UserModel.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed_password = get_password_hash(user.password)
    db_user = UserModel(username=user.username, email=user.email, hashed_password=hashed_password)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.post("/auth/login", response_model=Token)
def login(user_credentials: UserLogin, db: Session = Depends(get_db)):
    user = authenticate_user(db, user_credentials.username, user_credentials.password)
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/")
async def root():
    return JSONResponse(content={"message": "API running"})

@app.get("/ui")
async def ui():
    return templates.TemplateResponse("index.html", {"request": {}})

@app.get("/data/{port}")
async def get_data(port: str, current_user: UserModel = Depends(get_current_active_user)):
    if port not in ["aktau", "kuryk"]:
        raise HTTPException(status_code=404, detail="Port not found")
    
    data = await load_port_data(port)
    if not data:
        raise HTTPException(status_code=404, detail="No data available")
    
    return JSONResponse(content=data)

@app.get("/forecast/{port}")
async def get_forecast_endpoint(port: str, current_user: UserModel = Depends(get_current_active_user)):
    if port not in ["aktau", "kuryk"]:
        raise HTTPException(status_code=404, detail="Port not found")
    
    try:
        forecast = await generate_forecast(port)
        return JSONResponse(content=forecast)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Data file not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/update/{port}")
async def update_port(port: str, background_tasks: BackgroundTasks, current_user: UserModel = Depends(get_current_active_user)):
    if port not in ["aktau", "kuryk"]:
        raise HTTPException(status_code=404, detail="Port not found")
    
    background_tasks.add_task(update_port_data, port)
    return JSONResponse(content={"status": "updating", "port": port})

