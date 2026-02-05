from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from gee_managers.data_manager import load_port_data
from gee_managers.forecast_manager import generate_forecast
from gee_managers.gee_manager import initialize_gee, fetch_satellite_data, generate_images
from models.user import User as UserModel
from auth import get_current_active_user
import pandas as pd
import os
import logging
import base64

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["marine-data"],
    dependencies=[Depends(get_current_active_user)],
    responses={
        401: {"description": "Not authenticated"},
        404: {"description": "Resource not found"}
    }
)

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

@router.get(
    "/data/{port}",
    summary="Get monitoring data",
    description="Retrieve historical marine monitoring data for specified port",
    responses={
        200: {
            "description": "Monitoring data retrieved successfully",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "date": "2020-01-29",
                            "NDCI": -0.1763399412641121,
                            "Radar_VV": -15.838209889851184,
                            "Status": "Clear"
                        },
                        {
                            "date": "2020-02-12",
                            "NDCI": -0.0802688867417434,
                            "Radar_VV": -20.30308463521325,
                            "Status": "Clear"
                        }
                    ]
                }
            }
        },
        404: {"description": "Port not found or no data available"}
    }
)
async def get_data(port: str, current_user: UserModel = Depends(get_current_active_user)):
    if port not in ["aktau", "kuryk"]:
        raise HTTPException(status_code=404, detail="Port not found")

    data = await load_port_data(port)
    if not data:
        raise HTTPException(status_code=404, detail="No data available")

    return JSONResponse(content=data)

@router.get(
    "/forecast/{port}",
    summary="Get NDCI forecast",
    description="Generate ARIMA forecast for NDCI values for specified port",
    responses={
        200: {
            "description": "Forecast generated successfully",
            "content": {
                "application/json": {
                    "example": {
                        "forecast": [
                            {"date": "2024-01-15", "NDCI": -0.15, "lower": -0.25, "upper": -0.05},
                            {"date": "2024-01-16", "NDCI": -0.12, "lower": -0.22, "upper": -0.02}
                        ],
                        "confidence": 0.95
                    }
                }
            }
        },
        404: {"description": "Port not found or insufficient data for forecasting"}
    }
)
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

@router.post(
    "/update/{port}",
    summary="Update port data",
    description="Trigger background update of monitoring data for specified port",
    responses={
        200: {
            "description": "Update process started successfully",
            "content": {
                "application/json": {
                    "example": {"status": "updating", "port": "aktau"}
                }
            }
        },
        404: {"description": "Port not found"}
    }
)
async def update_port(port: str, background_tasks: BackgroundTasks, current_user: UserModel = Depends(get_current_active_user)):
    if port not in ["aktau", "kuryk"]:
        raise HTTPException(status_code=404, detail="Port not found")

    background_tasks.add_task(update_port_data, port)
    return JSONResponse(content={"status": "updating", "port": port})


@router.get(
    "/images/{port}",
    summary="Get monitoring images",
    description="Retrieve RGB and NDCI satellite images as base64 encoded data for specified port",
    responses={
        200: {
            "description": "Images retrieved successfully",
            "content": {
                "application/json": {
                    "example": {
                        "port": "aktau",
                        "images": {
                            "rgb": {
                                "filename": "Aktau_rgb.png",
                                "data": "iVBORw0KGgoAAAANSUhEUgAA...",
                                "mime_type": "image/png"
                            },
                            "ndci": {
                                "filename": "Aktau_ndci.png",
                                "data": "iVBORw0KGgoAAAANSUhEUgAA...",
                                "mime_type": "image/png"
                            }
                        }
                    }
                }
            }
        },
        404: {"description": "Port not found or no images available"}
    }
)
async def get_images(port: str, current_user: UserModel = Depends(get_current_active_user)):
    if port not in ["aktau", "kuryk"]:
        raise HTTPException(status_code=404, detail="Port not found")

    from config import settings
    import os

    rgb_filename = f"{port.capitalize()}_rgb.png"
    ndci_filename = f"{port.capitalize()}_ndci.png"

    full_rgb_path = os.path.join(settings.monitoring_shots_dir, rgb_filename)
    full_ndci_path = os.path.join(settings.monitoring_shots_dir, ndci_filename)

    images = {}

    # Load RGB image
    if os.path.exists(full_rgb_path):
        try:
            with open(full_rgb_path, "rb") as f:
                rgb_data = base64.b64encode(f.read()).decode('utf-8')
            images["rgb"] = {
                "filename": rgb_filename,
                "data": rgb_data,
                "mime_type": "image/png"
            }
        except Exception as e:
            logger.error(f"Error reading RGB image for {port}: {e}")

    # Load NDCI image
    if os.path.exists(full_ndci_path):
        try:
            with open(full_ndci_path, "rb") as f:
                ndci_data = base64.b64encode(f.read()).decode('utf-8')
            images["ndci"] = {
                "filename": ndci_filename,
                "data": ndci_data,
                "mime_type": "image/png"
            }
        except Exception as e:
            logger.error(f"Error reading NDCI image for {port}: {e}")

    if not images:
        raise HTTPException(status_code=404, detail="No images available")

    return JSONResponse(content={"port": port, "images": images})