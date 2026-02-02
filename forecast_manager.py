import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from statsmodels.tsa.arima.model import ARIMA
from sklearn.metrics import mean_squared_error
import os
from typing import Dict, Any
from config import settings

async def generate_forecast(port: str) -> Dict[str, Any]:
    file_path = os.path.join(settings.data_dir, f"{port}_history.csv")
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Data file for {port} not found")
    
    df = pd.read_csv(file_path)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')
    df.set_index('date', inplace=True)
    
    df_resampled = df['NDCI'].resample('14D').mean().interpolate(method='linear')
    
    model = ARIMA(df_resampled, order=settings.arima_order)
    model_fit = model.fit()
    
    forecast_result = model_fit.get_forecast(steps=12)
    future_forecast = forecast_result.predicted_mean
    conf_int = forecast_result.conf_int(alpha=0.05)
    
    plt.figure(figsize=(12, 6))
    plt.plot(df_resampled.index, df_resampled, label='Historical data (NDCI)', color='blue', alpha=0.6)
    
    last_date = df_resampled.index[-1]
    future_dates = pd.date_range(start=last_date, periods=13, freq='14D')[1:]
    
    plt.plot(future_dates, future_forecast, label='ARIMA Forecast', color='green', linewidth=2)
    plt.fill_between(future_dates, conf_int.iloc[:, 0], conf_int.iloc[:, 1], color='green', alpha=0.15, label='95% confidence interval')
    
    plt.title(f'Water Quality Forecast (NDCI) — Port {port.capitalize()}')
    plt.xlabel('Date')
    plt.ylabel('NDCI Index')
    plt.legend(loc='upper left')
    plt.grid(True, linestyle='--', alpha=0.5)
    
    plot_path = os.path.join(settings.plots_dir, f"{port}_forecast.png")
    plt.savefig(plot_path)
    plt.close()
    
    model_path = os.path.join(settings.models_dir, f"{port}_arima_model.pkl")
    model_fit.save(model_path)
    
    forecast_data = {
        "dates": future_dates.strftime('%Y-%m-%d').tolist(),
        "forecast": future_forecast.tolist(),
        "lower_bound": conf_int.iloc[:, 0].tolist(),
        "upper_bound": conf_int.iloc[:, 1].tolist()
    }
    
    return forecast_data