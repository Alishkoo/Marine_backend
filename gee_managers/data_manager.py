import pandas as pd
import os
from typing import List, Dict, Any
from config import settings

async def load_port_data(port: str) -> List[Dict[str, Any]]:
    file_path = os.path.join(settings.data_dir, f"{port}_history.csv")
    if not os.path.exists(file_path):
        return []
    
    df = pd.read_csv(file_path)
    df["date"] = pd.to_datetime(df["date"], format='mixed', dayfirst=False)
    df = df.sort_values("date")
    
    df["date"] = df["date"].dt.strftime('%Y-%m-%d')
    
    return df.to_dict('records')