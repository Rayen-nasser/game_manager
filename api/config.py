from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    mongo_uri: str = "mongodb://admin:secret@localhost:27018/gamedb?authSource=admin"
    postgres_dsn: str = "postgresql://gameuser:gamepass@localhost:5433/gamedb"
    log_dir: str = "./logs"

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
