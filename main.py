from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from data_manager import load_port_data
from forecast_manager import generate_forecast
from gee_manager import initialize_gee, fetch_satellite_data, generate_images
import pandas as pd
import os
import logging

logger = logging.getLogger(__name__)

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
    try:
        await initialize_gee()
    except:
        logger.warning("GEE not initialized on startup")
    yield

app = FastAPI(title="Marine Eco-Monitoring API", version="1.0.0", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/plots", StaticFiles(directory="plots"), name="plots")
templates = Jinja2Templates(directory="templates")

@app.get("/")
async def root():
    return JSONResponse(content={"message": "API running"})

@app.get("/ui")
async def ui():
    return templates.TemplateResponse("index.html", {"request": {}})

@app.get("/data/{port}")
async def get_data(port: str):
    if port not in ["aktau", "kuryk"]:
        raise HTTPException(status_code=404, detail="Port not found")
    
    data = await load_port_data(port)
    if not data:
        raise HTTPException(status_code=404, detail="No data available")
    
    return JSONResponse(content=data)

@app.get("/forecast/{port}")
async def get_forecast_endpoint(port: str):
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
async def update_port(port: str, background_tasks: BackgroundTasks):
    if port not in ["aktau", "kuryk"]:
        raise HTTPException(status_code=404, detail="Port not found")
    
    background_tasks.add_task(update_port_data, port)
    return JSONResponse(content={"status": "updating", "port": port})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)