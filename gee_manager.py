import ee
import ssl
import requests
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List
import logging
from config import settings

logger = logging.getLogger(__name__)

ssl._create_default_https_context = ssl._create_unverified_context

PORTS = {
    "kuryk": {"lat": 43.16909, "lon": 51.438764},
    "aktau": {"lat": 43.602246, "lon": 51.219814}
}

async def initialize_gee():
    try:
        if settings.gee_service_account_email and settings.gee_private_key_path:
            credentials = ee.ServiceAccountCredentials(settings.gee_service_account_email, settings.gee_private_key_path)
            ee.Initialize(credentials, project=settings.gee_project_id)
        else:
            ee.Initialize(project=settings.gee_project_id)
        logger.info("GEE initialized successfully")
    except Exception as e:
        logger.error(f"GEE initialization failed: {e}")
        raise

async def fetch_satellite_data(port: str) -> List[Dict[str, Any]]:
    if port not in PORTS:
        raise ValueError(f"Unknown port: {port}")
    
    coords = PORTS[port]
    point = ee.Geometry.Point([coords["lon"], coords["lat"]])
    region = point.buffer(10000).bounds()
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=14)
    
    logger.info(f"[{port}] Fetching data from {start_date.date()} to {end_date.date()}")
    
    new_entries = []
    current_date = start_date
    while current_date <= end_date:
        t1 = current_date.strftime('%Y-%m-%d')
        t2 = (current_date + timedelta(days=1)).strftime('%Y-%m-%d')
        
        s2_col = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED") \
            .filterBounds(point).filterDate(t1, t2) \
            .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 60))
        
        img = s2_col.first()
        if img.getInfo() is not None:
            try:
                ndci = img.normalizedDifference(['B4', 'B3'])
                val = ndci.reduceRegion(ee.Reducer.mean(), point.buffer(500), 10).get('nd').getInfo()
                
                s1 = ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(point).filterDate(t1, t2).first()
                v_radar = s1.select('VV').reduceRegion(ee.Reducer.mean(), point.buffer(1000), 10).get('VV').getInfo() if s1.getInfo() else -20
                
                if val is not None:
                    new_entries.append({
                        'date': t1,
                        'NDCI': val,
                        'Radar_VV': v_radar,
                        'Status': "Clear" if v_radar > -22 else "Potential Oil Spill"
                    })
                    logger.info(f"[{port}] Found data for {t1}: NDCI = {round(val, 4)}")
            except Exception as e:
                logger.warning(f"[{port}] Error processing {t1}: {e}")
        
        current_date += timedelta(days=1)
    
    if not new_entries:
        logger.warning(f"[{port}] No new satellite data found in the last 14 days")
    
    return new_entries

async def generate_images(port: str):
    if port not in PORTS:
        raise ValueError(f"Unknown port: {port}")
    
    coords = PORTS[port]
    point = ee.Geometry.Point([coords["lon"], coords["lat"]])
    region = point.buffer(5000).bounds() 
    
    logger.info(f"[{port}] Generating images for coordinates: lat={coords['lat']}, lon={coords['lon']}")
    
    if port == 'kuryk':
        days_range = 90
        cloud_threshold = 20  
    else:
        days_range = 60
        cloud_threshold = 50
    
    start = (datetime.now() - timedelta(days=days_range)).strftime('%Y-%m-%d')
    end = datetime.now().strftime('%Y-%m-%d')
    
    img = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(region)
        .filterDate(start, end)
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', cloud_threshold))
        .sort('system:time_start', False)
        .first()
    )
    
    if img.getInfo() is None:
        logger.warning(f"No suitable image found for {port} in the last {days_range} days with <{cloud_threshold}% clouds")
    
    view = {'region': region, 'dimensions': 2048, 'format': 'png'}
    
    rgb_url = img.getThumbURL({
        **view,
        'bands': ['B4', 'B3', 'B2'],
        'min': 0, 'max': 3000
    })
    
    ndci = img.normalizedDifference(['B4', 'B3'])
    ndci_url = ndci.getThumbURL({
        **view,
        'min': -0.1, 'max': 0.1,
        'palette': ['0000FF', 'FFFFFF', '00FF00', 'FFFF00', 'FF0000']
    })
    
    os.makedirs(settings.monitoring_shots_dir, exist_ok=True)
    rgb_path = os.path.join(settings.monitoring_shots_dir, f"{port.capitalize()}_rgb.png")
    ndci_path = os.path.join(settings.monitoring_shots_dir, f"{port.capitalize()}_ndci.png")
    
    with open(rgb_path, "wb") as f:
        f.write(requests.get(rgb_url).content)
    
    with open(ndci_path, "wb") as f:
        f.write(requests.get(ndci_url).content)
    
    logger.info(f"Images generated for {port}")