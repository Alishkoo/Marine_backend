from pydantic_settings import BaseSettings
from typing import List
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Settings(BaseSettings):
    gee_project_id: str
    gee_service_account_email: str = ""
    gee_private_key_path: str = ""
    arima_order_str: str = "5,1,0"
    data_dir: str = "data"
    plots_dir: str = "plots"
    models_dir: str = "models"
    static_dir: str = "static"
    monitoring_shots_dir: str = "static/monitoring_shots"

    db_user: str
    db_password: str
    db_host: str
    db_port: str
    db_name: str

    secret_key: str
    algorithm: str
    access_token_expire_minutes: int

    @property
    def database_url(self) -> str:
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"

    @property
    def arima_order(self) -> List[int]:
        return [int(x.strip()) for x in self.arima_order_str.split(',')]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()