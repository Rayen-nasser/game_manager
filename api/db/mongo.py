from pymongo import MongoClient
from pymongo.database import Database
from api.config import get_settings

_client: MongoClient | None = None


def get_mongo_client() -> MongoClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = MongoClient(settings.mongo_uri)
    return _client


def get_db() -> Database:
    return get_mongo_client()["gamedb"]


def close_mongo():
    global _client
    if _client:
        _client.close()
        _client = None
